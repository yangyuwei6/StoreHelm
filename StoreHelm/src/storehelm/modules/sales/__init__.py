from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from ...approvals.service import Executor
from ...persistence.repositories.changes import ChangeRepository
from .middleware import SalesMiddleware
from .tools import SALES_VIEWS, present_sales


def build_module(
    store: ChangeRepository, mcp: dict[str, BaseTool]
) -> tuple[list[BaseTool], dict[str, Executor], list[AgentMiddleware]]:
    tools = [mcp[name] for name in SALES_VIEWS]
    return [*tools, present_sales], {}, [SalesMiddleware()]
