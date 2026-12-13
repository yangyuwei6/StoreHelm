from pathlib import Path

import yaml
from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool


def load_skills() -> tuple[str, BaseTool]:
    skill_bodies: dict[str, str] = {}
    index: list[str] = []
    for path in sorted(Path(__file__).resolve().parent.glob("*/SKILL.md")):
        source = path.read_text(encoding="utf-8")
        frontmatter, separator, body = source.removeprefix("---\n").partition("\n---\n")
        if not source.startswith("---\n") or not separator or not body.strip():
            raise ValueError(f"{path}: SKILL.md 需要 YAML 头部和正文")

        metadata = yaml.safe_load(frontmatter)
        if not isinstance(metadata, dict):
            raise ValueError(f"{path}: YAML 头部需要包含 name 和 description")
        name = metadata.get("name")
        description = metadata.get("description")
        if (
            not isinstance(name, str) or not isinstance(description, str)
            or not name.strip() or not description.strip()
        ):
            raise ValueError(f"{path}: name 和 description 必须是非空字符串")
        name = name.strip()
        if name in skill_bodies:
            raise ValueError(f"{path}: Skill 名称重复：{name}")

        skill_bodies[name] = body.strip()
        index.append(f"- `{name}`：{description.strip()}")

    @tool
    def load_skill(skill_name: str, runtime: ToolRuntime) -> str | ToolMessage:
        """按系统提示词中的 Skill 名称加载完整的工作流程。"""
        if skill_name in skill_bodies:
            return skill_bodies[skill_name]
        available_skills = "、".join(skill_bodies) or "无"
        return ToolMessage(
            content=f"找不到 Skill `{skill_name}`。可用 Skill：{available_skills}。",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )

    return "\n".join(index), load_skill
