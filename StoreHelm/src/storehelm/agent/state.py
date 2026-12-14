from typing import Annotated, Any, NotRequired

from langchain.agents import AgentState

ProductDetails = dict[str, dict[str, Any] | None]


def merge_product_details(current: ProductDetails, incoming: ProductDetails) -> ProductDetails:
    """同批并行查询同一商品时，结果不一致就要求重新读取。"""
    merged = current | incoming
    for key in current.keys() & incoming.keys():
        if current[key] != incoming[key]:
            merged[key] = None
    return merged


class StoreHelmState(AgentState):
    memory_snapshot: NotRequired[str]
    product_details: NotRequired[Annotated[ProductDetails, merge_product_details]]
