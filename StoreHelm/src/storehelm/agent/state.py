from typing import Annotated, NotRequired

from langchain.agents import AgentState
from langgraph.channels import UntrackedValue

ProductVersions = dict[str, int | None]


def merge_product_versions(current: ProductVersions, incoming: ProductVersions) -> ProductVersions:
    """同批并行查询同一商品时，版本不一致就要求重新读取。"""
    merged = current | incoming
    for key in current.keys() & incoming.keys():
        if current[key] != incoming[key]:
            merged[key] = None
    return merged


class StoreHelmState(AgentState):
    # 只统计本次请求，不随会话检查点保存。
    tool_rounds: NotRequired[Annotated[int, UntrackedValue]]
    memory_snapshot: NotRequired[str]
    product_versions: NotRequired[Annotated[ProductVersions, merge_product_versions]]
