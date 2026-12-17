from typing import Annotated, Any, Literal

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from pydantic import Field

from ...agent.state import StoreHelmState

SALES_VIEWS = {
    "get_sales_overview": "overview",
    "get_sales_trend": "trend",
    "list_product_sales": "products",
    "get_sku_sales": "skus",
}


def find_sales_query(messages: list[BaseMessage], source_id: str) -> tuple[ToolMessage, dict[str, Any]] | None:
    """只有调用和结果都唯一且工具名一致时才展示，失败的重试也参与判重。"""
    calls = []
    results = []
    for message in messages:
        if isinstance(message, AIMessage):
            calls.extend(call for call in message.tool_calls if call["id"] == source_id)
        elif isinstance(message, ToolMessage) and message.tool_call_id == source_id:
            results.append(message)

    if len(calls) != 1 or len(results) != 1:
        return None
    call, result = calls[0], results[0]
    if result.status != "success" or result.name not in SALES_VIEWS or call["name"] != result.name:
        return None
    if not isinstance(result.artifact, dict) or not isinstance(result.artifact.get("structured_content"), dict):
        return None
    return result, call["args"]


@tool
def present_sales(
    source_id: Annotated[str, Field(description="原样复制销售查询结果首行的 source_id 值")],
    runtime: ToolRuntime[None, StoreHelmState],
    metric: Literal["revenue", "orders", "units_sold"] | None = None,
) -> ToolMessage:
    """按需展示已有销售图表。简单数字直接回答。每日趋势须选 metric，概览、商品榜和 SKU 表省略 metric。"""
    query = find_sales_query(runtime.state["messages"], source_id)
    if query is None:
        return ToolMessage(
            content="无法匹配销售结果。请核对查询结果首行的 source_id，不要猜测编号。仍无法匹配时用文字回答。",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )

    source, args = query
    is_trend = source.name == "get_sales_trend"
    if is_trend != (metric is not None):
        return ToolMessage(
            content="只有每日趋势需要 metric，其他展示请省略该参数。",
            tool_call_id=runtime.tool_call_id,
            status="error",
        )

    # 范围和排序取自原始查询参数，展示工具不允许重写。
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
