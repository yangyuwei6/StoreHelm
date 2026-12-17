from pathlib import Path

import yaml
from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel, ConfigDict, ValidationError


class SkillMetadata(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, str_min_length=1)

    name: str
    description: str


def load_skills() -> tuple[str, BaseTool]:
    skill_bodies: dict[str, str] = {}
    index: list[str] = []
    for path in sorted(Path(__file__).resolve().parent.glob("*/SKILL.md")):
        source = path.read_text(encoding="utf-8")
        frontmatter, separator, body = source.removeprefix("---\n").partition("\n---\n")
        if not source.startswith("---\n") or not separator or not body.strip():
            raise ValueError(f"{path}: SKILL.md 需要 YAML 头部和正文")

        try:
            metadata = SkillMetadata.model_validate(yaml.safe_load(frontmatter))
        except ValidationError as exc:
            raise ValueError(f"{path}: name 和 description 必须是非空字符串") from exc
        name = metadata.name
        if name in skill_bodies:
            raise ValueError(f"{path}: Skill 名称重复：{name}")

        skill_bodies[name] = body.strip()
        index.append(f"- `{name}`：{metadata.description}")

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
