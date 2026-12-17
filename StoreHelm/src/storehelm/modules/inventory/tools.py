from typing import Annotated
from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from pydantic import Field

from .proposals import InventoryProposalService


def build_proposal_tool(service: InventoryProposalService) -> BaseTool:
    @tool
    async def propose_inventory_adjustment(
        product_id: Annotated[int, Field(gt=0, description="具体规格的 SKU ID")],
        quantity_delta: Annotated[int, Field(strict=True, description="实际入库填正整数，出库填负整数")],
        note: Annotated[str, Field(min_length=1, description="商家确认的出入库原因")],
        runtime: ToolRuntime,
        replaces_change_id: UUID | None = None,
    ) -> dict | ToolMessage:
        """仅为明确要求登记的实际出入库创建单个 SKU 的待审提案。咨询、备货计划和未到货采购不创建提案。"""
        try:
            change = await service.create(
                UUID(runtime.config["configurable"]["thread_id"]),
                runtime.tool_call_id,
                product_id,
                quantity_delta,
                note=note,
                replaces=replaces_change_id,
            )
        except ValueError as exc:
            return ToolMessage(content=str(exc), status="error", tool_call_id=runtime.tool_call_id)
        return {
            "change_id": str(change.change_id),
            "target_name": change.target_name,
            "before": change.before_values,
            "after": change.after_values,
            "status": change.status,
        }

    return propose_inventory_adjustment
