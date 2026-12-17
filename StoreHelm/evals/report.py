import json
from collections import Counter
from datetime import datetime
from math import ceil


def save_report(directory, model, rows, planned):
    directory.mkdir(exist_ok=True)
    stem = directory / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    turns = [turn for row in rows for turn in row["turns"]]
    counts = Counter(row["status"] for row in rows)
    latency = sorted(turn["seconds"] for turn in turns)
    totals = {
        "planned": planned, "not_run": planned - len(rows),
        "passed": counts["PASS"], "failed": counts["FAIL"], "errors": counts["ERROR"],
        "warnings": sum(bool(t["warnings"]) for t in turns),
        "calls": sum(len(t["calls"]) for t in turns),
        "p95_turn_seconds": latency[ceil(len(latency) * .95) - 1] if turns else None,
        **{k: sum(t[k] for t in turns) for k in ("rounds", "input_tokens", "output_tokens")},
    }
    report = {"model": model, "summary": totals, "cases": rows}
    stem.with_suffix(".json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    summary = (f"通过 {counts['PASS']}/{planned}，失败 {counts['FAIL']}，运行错误 {counts['ERROR']}，"
               f"未运行 {totals['not_run']}，有提醒的对话 {totals['warnings']} 轮")
    lines = ["# StoreHelm 评测", "", model, "", summary, "",
             f"已完成对话的输入 / 输出 Token 合计 {totals['input_tokens']} / {totals['output_tokens']}，"
             f"单轮 P95 耗时 {totals['p95_turn_seconds']} 秒。", "",
             "| 用例 | 次数 | 结果 | 工具调用 / 轮数 | 输入 / 输出 Token | 耗时（秒） | 失败与提醒 |",
             "|---|---|---|---|---|---|---|"]
    for row in rows:
        steps = row["turns"]
        notes = [f"第 {i} 轮 {msg}" for i, step in enumerate(steps, 1)
                 for msg in step["failures"] + step["warnings"]]
        if "error" in row:
            notes.append(row["error"])
        detail = "，".join(notes).replace("|", " / ")
        lines.append(f"| {row['id']} | {row['trial']} | {row['status']} | "
                     f"{sum(len(t['calls']) for t in steps)} / {sum(t['rounds'] for t in steps)} | "
                     f"{sum(t['input_tokens'] for t in steps)} / {sum(t['output_tokens'] for t in steps)} | "
                     f"{sum(t['seconds'] for t in steps):.2f} | {detail} |")
    stem.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary)
    print(stem.with_suffix(".md"))
