from langchain.agents import create_agent
from langchain.agents.middleware import SummarizationMiddleware
from langchain_core.tools import BaseTool

from ..skills.loader import load_skills
from .middleware import ToolErrorMiddleware, ToolRoundLimitMiddleware, with_beijing_time
from .prompts import SUMMARY_PROMPT, build_system_prompt
from .state import StoreHelmState


def build_agent(model, tools: list[BaseTool], *, checkpointer, max_tool_rounds: int, middleware=()):
    skill_index, load_skill = load_skills()
    summary = SummarizationMiddleware(
        model=model,
        trigger=("tokens", 40_000),
        keep=("tokens", 10_000),
        trim_tokens_to_summarize=None,
        summary_prompt=SUMMARY_PROMPT,
    )
    return create_agent(
        model=model,
        state_schema=StoreHelmState,
        tools=[*tools, load_skill],
        system_prompt=build_system_prompt(skill_index),
        checkpointer=checkpointer,
        middleware=[
            *middleware,
            with_beijing_time,
            ToolRoundLimitMiddleware(max_tool_rounds),
            ToolErrorMiddleware(),
            summary,
        ],
    )
