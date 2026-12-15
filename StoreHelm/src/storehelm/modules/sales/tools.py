from typing import Annotated, Literal

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field

from ...agent.state import StoreHelmState

SALES_VIEWS = {
    "get_sales_overview": "overview",
    "get_sales_trend": "trend",
    "list_product_sales": "products",
    "get_sku_sales": "skus",
}


@tool
def present_sales(
    source_id: Annotated[str, Field(description="已完成的销售查询的 tool_call_id")],
    runtime: ToolRuntime[None, StoreHelmState],
    metric: Literal["revenue", "orders", "units_sold"] | None = None,
) -> ToolMessage:
    """展示已有销售结果，一次一份。每日趋势须选 metric，概览、商品榜和 SKU 表省略 metric。"""
    messages = runtime.state["messages"]
    sources = [
        msg
        for msg in messages
        if isinstance(msg, ToolMessage)
        and msg.name in SALES_VIEWS
        and msg.status == "success"
        and isinstance(msg.artifact, dict)
        and isinstance(msg.artifact.get("structured_content"), dict)
    ]
    matches = [msg for msg in sources if msg.tool_call_id == source_id]
    if len(matches) != 1:
        available = [
            (msg.tool_call_id, msg.name, msg.artifact["structured_content"]["period"])
            for msg in sources[-4:]
        ]
        return ToolMessage(
            content=f"引用无效或不唯一。最近的查询如下，找不到目标时请重新查询。{available}",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )

    source = matches[0]
    is_trend = source.name == "get_sales_trend"
    if is_trend != (metric is not None):
        return ToolMessage(
            content="只有每日趋势需要 metric，其他展示请省略该参数。",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )

    # 范围和排序取自原始查询参数，展示工具不允许重写。
    args = next((
        call["args"]
        for msg in reversed(messages) if isinstance(msg, AIMessage)
        for call in msg.tool_calls
        if call["id"] == source_id and call["name"] == source.name
    ), None)
    if args is None:
        return ToolMessage(
            content="原始查询参数已不在上下文中，请先重新查询。",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )
    view = {
        "component": SALES_VIEWS[source.name],
        "metric": metric or args.get("sort_by", "revenue"),
        "family_id": args.get("family_id"),
        "product_id": args.get("product_id"),
    }
    runtime.stream_writer({**view, "data": source.artifact["structured_content"]})
    return ToolMessage(
        content="已展示销售数据。",
        name="present_sales",
        tool_call_id=runtime.tool_call_id,
        artifact={"source_message_id": source.id, "view": view},
    )
