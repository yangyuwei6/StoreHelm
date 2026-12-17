from collections.abc import AsyncIterator
from datetime import datetime

from langchain_core.messages import AIMessage, AIMessageChunk, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph


def session_config(session_id: str) -> RunnableConfig:
    return {"configurable": {"thread_id": session_id}}


def assistant_reply(message: AIMessage) -> dict | None:
    meta = message.additional_kwargs
    if not message.text.strip() or meta.get("hidden"):
        return None
    calling = message.tool_calls or message.invalid_tool_calls or meta.get("tool_calls") or meta.get("function_call")
    return {"role": "commentary" if calling else "assistant", "text": message.text}


async def stream_turn(
    agent: CompiledStateGraph,
    session_id: str,
    message: str,
    received_at: datetime,
    replies: list[dict],
) -> AsyncIterator[tuple[str, dict]]:
    user = HumanMessage(message, additional_kwargs={"received_at": received_at})
    positions = {}
    async for part in agent.astream(
        {"messages": [user]},
        config=session_config(session_id),
        stream_mode=["messages", "custom", "values"],
        version="v2",
    ):
        if part["type"] == "values":
            # 只收集本轮完整回复。同一消息可能被中间件改写，按 ID 原位更新。
            last = part["data"]["messages"][-1]
            if isinstance(last, AIMessage) and (reply := assistant_reply(last)):
                if last.id in positions:
                    replies[positions[last.id]] = reply
                else:
                    positions[last.id] = len(replies)
                    replies.append(reply)
            continue
        if part["type"] == "custom":
            replies.append({"role": "ui", "view": part["data"]})
            yield "ui", part["data"]
            continue
        chunk, _ = part["data"]
        if isinstance(chunk, AIMessageChunk) and chunk.text:
            yield "token", {"text": chunk.text}
