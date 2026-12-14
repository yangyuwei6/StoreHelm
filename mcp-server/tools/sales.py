from datetime import date
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import Field

from go_client import GoBackendClient

StartDate = Annotated[date, Field(description="出库开始日期，含当天，YYYY-MM-DD（北京时间）")]
EndDate = Annotated[date, Field(description="出库结束日期，含当天，YYYY-MM-DD（北京时间）")]
FamilyID = Annotated[int, Field(gt=0, description="商品族 ID，即 search_products 的商品主记录 ID")]
ProductID = Annotated[int, Field(gt=0, description="具体 SKU ID，即商品详情中 variants 的 ID")]


async def get_sales_overview(
    ctx: Context,
    start_date: StartDate,
    end_date: EndDate,
) -> dict[str, Any]:
    """汇总指定周期全店已出库的销售额、订单量、销售件数和平均订单金额。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.sales_report("overview", start_date=start_date, end_date=end_date)


async def get_sales_trend(
    ctx: Context,
    start_date: StartDate,
    end_date: EndDate,
    family_id: FamilyID | None = None,
    product_id: ProductID | None = None,
) -> dict[str, Any]:
    """按日查询已出库销售趋势，最多 90 个自然日。默认查全店，family_id 和 product_id 最多传一个。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.sales_report(
        "trend",
        start_date=start_date,
        end_date=end_date,
        family_id=family_id,
        product_id=product_id,
    )


async def list_product_sales(
    ctx: Context,
    start_date: StartDate,
    end_date: EndDate,
    sort_by: Literal["revenue", "units_sold"] = "revenue",
    limit: Annotated[int, Field(ge=1, le=25)] = 10,
) -> dict[str, Any]:
    """按销售额或件数降序列出本期已出库商品。has_more 为真时，未上榜不能视为零销量。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.sales_report(
        "products",
        start_date=start_date,
        end_date=end_date,
        sort_by=sort_by,
        limit=limit,
    )


async def get_sku_sales(
    ctx: Context,
    start_date: StartDate,
    end_date: EndDate,
    product_ids: Annotated[list[ProductID], Field(min_length=1, max_length=50)],
) -> dict[str, Any]:
    """批量查询 SKU 已出库件数和销售额，按 ID 首次出现顺序返回。不校验商品目录，无匹配记录补零。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.sales_report(
        "skus", start_date=start_date, end_date=end_date, product_ids=product_ids
    )


def register_sales_tools(mcp: FastMCP) -> None:
    mcp.add_tool(get_sales_overview, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(get_sales_trend, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(list_product_sales, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(get_sku_sales, annotations=ToolAnnotations(readOnlyHint=True))
