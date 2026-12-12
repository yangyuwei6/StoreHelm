"""唯一装配入口。模型可见工具和审批执行器分别注册。"""

from langchain_core.tools import BaseTool

from .changes.service import ApprovalService
from .changes.tools import build_pending_tool, build_status_tool
from .changes.models import ChangeStore
from .integrations.mcp.product import MCPProductGateway
from .modules.product.proposals import PRODUCT_CONTENT_UPDATE, ProductProposalService
from .modules.product.tools import build_proposal_tool


def build_capabilities(
    store: ChangeStore, tools: dict[str, BaseTool]
) -> tuple[list[BaseTool], ApprovalService]:
    gateway = MCPProductGateway(tools["update_product_content"])
    products = ProductProposalService(store, gateway)

    # 写工具仅由审批执行器调用。不要把 MCP 返回的全部工具暴露给模型。
    agent_tools = [
        tools["search_products"],
        tools["get_product_detail"],
        build_proposal_tool(products),
        build_pending_tool(store),
        build_status_tool(store),
    ]
    approvals = ApprovalService(store, {PRODUCT_CONTENT_UPDATE: products.apply})
    return agent_tools, approvals
