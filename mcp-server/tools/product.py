from typing import Annotated, Any, Literal

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel, ConfigDict, Field

from go_client import GoBackendClient


class ProductContentChanges(BaseModel):
    """只提供要修改的字段。"""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    category: str | None = None
    short_description: str | None = None
    long_description: str | None = None
    image_url: str | None = None
    attributes: Annotated[
        dict[str, Any] | None, Field(description="仅传要修改的属性，嵌套对象递归合并，数组整体替换，键值为 null 时删除该键")
    ] = None
    content_quality: Literal["good", "needs_work", "poor"] | None = None


async def search_products(
    ctx: Context,
    keyword: Annotated[str, Field(description="商品名称、SKU 名称或 SKU 编码关键词")] = "",
    category: Annotated[str, Field(description="商品类目")] = "",
    content_quality: Annotated[
        Literal["good", "needs_work", "poor"] | None,
        Field(description="按商品内容质量筛选"),
    ] = None,
    cursor: Annotated[
        str, Field(pattern=r"^[0-9]*$", description="上一页的 next_cursor，首页省略")
    ] = "",
    page_size: Annotated[
        int | None, Field(ge=1, le=100, description="每页条数，默认 20")
    ] = None,
) -> dict[str, Any]:
    """按关键词、类目和内容质量搜索商品，返回商品主记录和分页信息。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.search_products(
        keyword=keyword.strip(),
        category=category.strip(),
        content_quality=content_quality,
        cursor=cursor,
        page_size=page_size,
    )


async def get_product_detail(
    id: Annotated[int, Field(gt=0, description="search_products 返回的商品主记录 ID")],
    ctx: Context,
) -> dict[str, Any]:
    """查询商品资料、属性和旗下 SKU。"""
    api: GoBackendClient = ctx.request_context.lifespan_context
    return await api.get_product_detail(id)


async def update_product_content(
    id: Annotated[int, Field(gt=0, description="search_products 返回的商品主记录 ID")],
    changes: ProductContentChanges,
    expected_version: Annotated[int, Field(gt=0, description="审批提案保存的商品资料版本号")],
    ctx: Context,
) -> dict[str, Any]:
    """用户确认后更新商品资料，只写入 changes 中提供的字段。"""
    body = changes.model_dump(exclude_none=True)
    if body.get("attributes") == {}:
        del body["attributes"]
    if not body:
        raise ValueError("至少提供一个要修改的商品字段")

    api: GoBackendClient = ctx.request_context.lifespan_context
    updated = await api.update_product_content(id, body, expected_version)
    return {"id": id, "updated": updated}


def register_product_tools(mcp: FastMCP) -> None:
    mcp.add_tool(search_products, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(get_product_detail, annotations=ToolAnnotations(readOnlyHint=True))
    mcp.add_tool(update_product_content)
