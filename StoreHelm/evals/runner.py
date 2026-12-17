"""从 StoreHelm 目录执行 python -B -m evals，显式传 --live 才调用模型。"""

import argparse
import asyncio
import json
import os
import re
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic
from uuid import uuid4

from .graders import Case, grade
from .report import save_report

ROOT = Path(__file__).parent


def load_cases():
    cases = {}
    for path in sorted((ROOT / "cases").glob("*.json")):
        for entry in json.loads(path.read_text(encoding="utf-8")):
            case = Case.model_validate(entry)
            if case.id in cases:
                raise ValueError(f"重复的用例 ID {case.id}")
            for turn in case.turns:
                for pattern in turn.reply:
                    re.compile(pattern)
            cases[case.id] = case
    return cases


class SessionPool:
    """固定连接，保证仓库读写的都是当前连接上的临时表。"""

    def __init__(self, conn):
        self.conn = conn

    @asynccontextmanager
    async def connection(self):
        yield self.conn


async def run_turn(agent, session_id, question):
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

    start = monotonic()
    views = []
    user = HumanMessage(content=question, id=str(uuid4()))
    config = {"configurable": {"thread_id": str(session_id)}}
    async for mode, value in agent.astream(
        {"messages": [user]}, config=config, stream_mode=["values", "custom"], version="v1"
    ):
        if mode == "values":
            messages = value["messages"]
        elif mode == "custom" and "component" in value:
            views.append({k: v for k, v in value.items() if k != "data"})

    offset = next(i for i, msg in enumerate(messages) if msg.id == user.id)
    current = messages[offset + 1:]
    replies = [msg for msg in current if isinstance(msg, AIMessage)]
    results = {msg.tool_call_id: msg.status for msg in current if isinstance(msg, ToolMessage)}
    calls = [
        {**call, "status": results.get(call["id"], "missing")}
        for msg in replies for call in msg.tool_calls
    ]
    return {
        "question": question,
        "answer": replies[-1].text,
        "views": views,
        "calls": calls,
        "rounds": sum(bool(msg.tool_calls) for msg in replies),
        "seconds": round(monotonic() - start, 2),
        **{key: sum((msg.usage_metadata or {}).get(key, 0) for msg in replies)
           for key in ("input_tokens", "output_tokens")},
    }


async def run_case(case, settings, tools, hooks, store):
    from langgraph.checkpoint.memory import InMemorySaver
    from storehelm.agent.factory import build_agent

    session_id = uuid4()
    agent = build_agent(settings.model, tools, checkpointer=InMemorySaver(),
                        max_tool_rounds=settings.max_tool_rounds, middleware=hooks)
    row = {"id": case.id, "turns": [], "status": "PASS"}
    previous = []
    for turn in case.turns:
        try:
            async with asyncio.timeout(150):
                trace = await run_turn(agent, session_id, turn.ask)
            changes = await store.for_session(session_id)
            failures, warnings = grade(turn, trace, changes, previous)
            trace.update(failures=failures, warnings=warnings, changes=[
                {"kind": c.kind, "target": c.target_id, "status": c.status, "after": c.after_values}
                for c in changes
            ])
            row["turns"].append(trace)
            if failures:
                row["status"] = "FAIL"
            previous = changes
        except Exception as exc:
            # 接口错误和超时单列，报告不写入可能含凭证的原始异常消息。
            row.update(status="ERROR", error=type(exc).__name__, question=turn.ask)
            break
    return row


async def run(selected, repeat):
    os.environ.update(LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false", LANGSMITH_TRACING_V2="false")
    from psycopg import AsyncConnection
    from psycopg.rows import dict_row
    from storehelm.bootstrap import build_capabilities
    from storehelm.config import load_settings
    from storehelm.integrations.mcp import open_mcp_tools
    from storehelm.persistence.repositories.changes import ChangeRepository

    settings = load_settings()
    rows = []
    async with await AsyncConnection.connect(
        settings.postgres_dsn, autocommit=True, row_factory=dict_row
    ) as conn, open_mcp_tools(settings.mcp_url) as mcp:
        await conn.execute("CREATE TEMP TABLE changes (LIKE public.changes INCLUDING ALL)")
        await conn.execute("SET search_path TO pg_temp")
        store = ChangeRepository(SessionPool(conn))
        tools, _, hooks = build_capabilities(store, mcp)
        # 只运行模型可见工具，不启动审批执行、记忆队列或正式会话服务。
        if {"adjust_inventory", "update_product_content"} & {t.name for t in tools}:
            raise RuntimeError("检测到直接写工具，取消评测")
        for trial in range(1, repeat + 1):
            for case in selected:
                row = await run_case(case, settings, tools, hooks, store)
                rows.append(dict(row, trial=trial))
                print(trial, case.id, row["status"], row.get("error", ""), flush=True)
                if row["status"] == "ERROR":
                    break
            if rows[-1]["status"] == "ERROR":
                break
    save_report(ROOT / "reports", settings.model, rows, len(selected) * repeat)
    return 2 if rows[-1]["status"] == "ERROR" else int(any(r["status"] == "FAIL" for r in rows))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filters", nargs="*", help="用例组或完整 ID，默认全部")
    parser.add_argument("--live", action="store_true", help="调用已配置的真实模型，会产生费用")
    parser.add_argument("--repeat", type=int, default=1, help="独立运行次数")
    args = parser.parse_args()
    cases = load_cases()
    groups = {key.split("-")[0] for key in cases}
    if args.repeat < 1 or set(args.filters) - groups - cases.keys():
        parser.error("检查组名、用例 ID 和重复次数")
    selected = [c for key, c in cases.items()
                if not args.filters or key in args.filters or key.split("-")[0] in args.filters]
    print(f"{len(selected)} 个场景，{sum(len(c.turns) for c in selected)} 轮对话，重复 {args.repeat} 次")
    if not args.live:
        for case in selected:
            print(case.id, case.turns[0].ask)
        print("仅校验用例。添加 --live 运行真实模型。")
        return
    raise SystemExit(asyncio.run(run(selected, args.repeat), loop_factory=asyncio.SelectorEventLoop))
