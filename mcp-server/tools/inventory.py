from typing import Annotated, Any

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from go_client import GoBackendClient
from tools.sales import EndDate, ProductID, StartDate

QuantityDelta = Annotated[int, Field(strict=True, gt=0)] | Annotated[int, Field(strict=True, lt=0)]
Cursor = Annotated[str, Field(pattern=r"^[0-9]+$", description="上一页的 next_cursor，首页省略")]
PageSize = Annotated[int, Field(ge=1, le=50)]


async def get_sku_inventory(
    ctx: Context,
    product_ids: Annotated[list[ProductID], Field(min_length=1, max_length=50)],
) -> dict[str, Any]:
    """按 SKU ID 批量查当前实物库存。0 表示缺货，null 表示未建账，目录缺失的 ID 在 missing_product_ids 中。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.inventory_report("skus", product_ids=product_ids)


async def list_inventory(
    ctx: Context,
    max_qty: Annotated[int | None, Field(ge=0)] = None,
    cursor: Cursor | None = None,
    page_size: PageSize = 20,
) -> dict[str, Any]:
    """按 SKU ID 分页查已建账库存。max_qty 包含上限，传 0 只查缺货，省略查全部。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.inventory_report("balances", max_qty=max_qty, cursor=cursor, page_size=page_size)


async def get_inventory_alerts(
    ctx: Context,
    start_date: StartDate,
    end_date: EndDate,
    low_qty: Annotated[int, Field(ge=0)] = 5,
    risk_days: Annotated[int, Field(ge=1, le=365)] = 7,
    slow_min_qty: Annotated[int, Field(gt=0)] = 1,
    slow_max_sales: Annotated[int, Field(ge=0)] = 0,
    cursor: Cursor | None = None,
    page_size: PageSize = 20,
) -> dict[str, Any]:
    """按本仓历史出库量和当前库存分页查启用 SKU 的缺货、低库存、预计售罄和滞销预警。一条可命中多项。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.inventory_report(
        "alerts", start_date=start_date, end_date=end_date, low_qty=low_qty, risk_days=risk_days,
        slow_min_qty=slow_min_qty, slow_max_sales=slow_max_sales, cursor=cursor, page_size=page_size,
    )


async def adjust_inventory(
    ctx: Context,
    warehouse_id: Annotated[int, Field(gt=0)],
    product_id: ProductID,
    quantity_delta: QuantityDelta,
    request_id: Annotated[str, Field(min_length=1, max_length=64, pattern=r"\S")],
    expected_qty: Annotated[int | None, Field(ge=0)] = None,
) -> dict[str, Any]:
    """审批执行器登记实际出入库。正数入库，负数出库。request_id 用于幂等，expected_qty 用于核对原余额。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.adjust_inventory(warehouse_id, product_id, quantity_delta, request_id, expected_qty)


def register_inventory_tools(mcp: FastMCP) -> None:
    mcp.add_tool(get_sku_inventory, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(list_inventory, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(get_inventory_alerts, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(adjust_inventory, annotations=ToolAnnotations(readOnlyHint=False, idempotentHint=True))
