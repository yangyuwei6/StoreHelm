from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from ...approvals.service import Executor
from ...persistence.repositories.changes import ChangeRepository
from .middleware import ProductMiddleware
from .proposals import PRODUCT_CONTENT_UPDATE, ProductProposalService
from .tools import build_proposal_tool


def build_module(
    store: ChangeRepository, mcp: dict[str, BaseTool]
) -> tuple[list[BaseTool], dict[str, Executor], list[AgentMiddleware]]:
    detail = mcp["get_product_detail"]
    proposals = ProductProposalService(store, detail, mcp["update_product_content"])
    tools = [mcp["search_products"], detail, build_proposal_tool(proposals)]
    return tools, {PRODUCT_CONTENT_UPDATE: proposals.apply}, [ProductMiddleware()]
