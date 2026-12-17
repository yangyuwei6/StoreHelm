from langchain.agents.middleware import AgentMiddleware
from langchain_core.tools import BaseTool

from ...approvals.service import Executor
from ...persistence.repositories.changes import ChangeRepository
from .proposals import INVENTORY_ADJUSTMENT, InventoryProposalService
from .tools import build_proposal_tool


def build_module(
    store: ChangeRepository, mcp: dict[str, BaseTool]
) -> tuple[list[BaseTool], dict[str, Executor], list[AgentMiddleware]]:
    lookup = mcp["get_sku_inventory"]
    proposals = InventoryProposalService(store, lookup, mcp["adjust_inventory"])
    tools = [lookup, mcp["list_inventory"], mcp["get_inventory_alerts"], build_proposal_tool(proposals)]
    return tools, {INVENTORY_ADJUSTMENT: proposals.apply}, []
