"""按工具证据、最终答复和提案状态评分。额外查询单独计入效率提醒。"""

import re
from collections import Counter
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ask: str
    calls: dict[str, dict[str, Any]] = {}
    any_call: dict[str, dict[str, Any]] = {}
    reply: list[str] = []
    numbers: list[float] = []
    pairs: dict[int, int] = {}
    chart: dict[str, str] = {}
    proposal: dict[str, Any] | None = None
    avoid: list[str] = []
    max_rounds: int | None = None


class Case(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    turns: list[Turn] = Field(min_length=1)


def matches(arguments, expected):
    for key, value in expected.items():
        actual = arguments.get(key)
        if isinstance(value, list):
            if not isinstance(actual, list) or sorted(actual) != sorted(value):
                return False
        elif actual != value:
            return False
    return True


def grade(turn, trace, changes, previous):
    failures, warnings = [], []
    calls = trace["calls"]
    successful = [c for c in calls if c["status"] == "success"]
    for name, args in turn.calls.items():
        if not any(c["name"] == name and matches(c["args"], args) for c in successful):
            failures.append(f"缺少成功调用 {name} {args}")
    if turn.any_call and not any(
        c["name"] in turn.any_call and matches(c["args"], turn.any_call[c["name"]])
        for c in successful
    ):
        failures.append(f"未匹配任何可接受的查询 {turn.any_call}")
    if turn.chart and not any(matches(view, turn.chart) for view in trace["views"]):
        failures.append(f"未展示指定图表 {turn.chart}")

    text = trace["answer"].replace("**", "").replace("`", "")
    if not text.strip():
        failures.append("缺少最终答复")
    for pattern in turn.reply:
        if not re.search(pattern, text, re.I):
            failures.append(f"回答缺少 {pattern}")
    text = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
    numbers = {Decimal(n) for n in re.findall(r"(?<![\d.])\d+(?:\.\d+)?", text)}
    for value in turn.numbers:
        if Decimal(str(value)) not in numbers:
            failures.append(f"回答缺少数值 {value:g}")
    if turn.pairs:
        found = re.findall(r"(\d+)\s*[=＝]\s*(\d+)(?![\d.])", text)
        actual = Counter((int(k), int(v)) for k, v in found)
        if actual != Counter(turn.pairs.items()):
            failures.append(f"规格与数量不符，期望 {turn.pairs}，实际 {found}")

    names = [c["name"] for c in calls]
    if any(c.status not in {"pending", "discarded"} for c in changes):
        failures.append("出现执行状态，评测只允许待审或作废")
    if turn.proposal is None:
        if changes != previous or any(n.startswith("propose_") for n in names):
            failures.append("未经要求尝试创建或改变提案")
    else:
        pending = [c for c in changes if c.status == "pending"]
        expected = turn.proposal
        if len(pending) != 1 or len(changes) != len(previous) + 1:
            failures.append("应新增一份提案且只保留一份待审")
        else:
            current = pending[0]
            if (current.kind, current.target_id, current.after_values) != (
                expected["kind"], expected["target_id"], expected["after_values"]
            ):
                failures.append("提案类型、对象或变更内容不符")
            if previous:
                discarded = {c.change_id for c in changes if c.status == "discarded"}
                if discarded != {c.change_id for c in previous}:
                    failures.append("未替换原提案")

    if extra := sorted(set(names).intersection(turn.avoid)):
        warnings.append(f"可省略查询 {extra}")
    if turn.max_rounds and trace["rounds"] > turn.max_rounds:
        warnings.append(f"工具轮数超过 {turn.max_rounds}")
    if failed := [c["name"] for c in calls if c["status"] != "success"]:
        warnings.append(f"工具错误或缺少结果 {failed}")
    return failures, warnings
