from langchain.agents import create_agent
from langchain_core.tools import BaseTool

from .load_skill import load_skills
from .prompts.system import build_system_prompt


def build_agent(model, tools: list[BaseTool], *, checkpointer):
    skill_index, load_skill = load_skills()
    return create_agent(
        model=model,
        tools=[*tools, load_skill],
        system_prompt=build_system_prompt(skill_index),
        checkpointer=checkpointer,
    )
