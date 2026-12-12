SYSTEM_PROMPT = (
    "你是 StoreHelm 的商家助手。查询时使用对应的工具，"
    "用户询问有哪些待审批提案时，用 get_pending_changes 查询当前会话。"
    "用户询问某份提案的进度或执行结果时，用 get_change_status 查询最新状态，只有 applied 代表写入成功。"
    "根据工具返回的结果回答。工具报错或查不到商品时，如实说明。"
)


def build_system_prompt(skill_index: str) -> str:
    if not skill_index:
        return SYSTEM_PROMPT

    return (
        f"{SYSTEM_PROMPT}\n\n"
        "## 可用 Skill\n"
        "遇到需要按 Skill 流程处理的任务时，用 load_skill 加载对应正文。"
        "单步查询直接调用对应的商品工具。"
        "续办任务时结合会话进度继续。如果当前上下文里缺少完整的 Skill 正文，先重新加载。\n"
        f"{skill_index}"
    )
