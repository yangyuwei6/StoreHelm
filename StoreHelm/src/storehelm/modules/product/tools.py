from collections.abc import Sequence
from typing import Annotated
from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import BaseMessage, ToolMessage
from langchain_core.tools import BaseTool
from pydantic import Field

from ...changes.models import Values
from .proposals import ProductProposalService
from .schemas import ProductContentChanges


def latest_detail(messages: Sequence[BaseMessage], product_id: int) -> Values | None:
    """只信任详情工具的实际返回值，忽略模型和用户提供的文本。"""
    for message in reversed(messages):
        if not isinstance(message, ToolMessage) or message.name != "get_product_detail":
            continue
        if message.status != "success" or not isinstance(message.artifact, dict):
            continue
        detail = message.artifact.get("structured_content")
        if isinstance(detail, dict) and detail.get("id") == product_id:
            return detail
    return None


def build_proposal_tool(service: ProductProposalService) -> BaseTool:
    @tool
    async def propose_product_update(
        id: Annotated[int, Field(gt=0)],
        changes: ProductContentChanges,
        runtime: ToolRuntime,
        replaces_change_id: UUID | None = None,
        note: Annotated[str | None, Field(description="用一句话说明修改依据，展示在审批卡片上")] = None,
    ):
        """为已读详情的商品创建审批提案。修改已有待审批提案时传其 replaces_change_id。"""
        detail = latest_detail(runtime.state["messages"], id)
        if detail is None:
            return "请先调用 get_product_detail 读取这个商品的完整详情，再创建提案。"
        try:
            change_id = await service.create(
                UUID(runtime.config["configurable"]["thread_id"]),
                runtime.tool_call_id,
                id,
                detail,
                changes,
                replaces=replaces_change_id,
                note=note,
            )
        except ValueError as exc:
            return str(exc)
        return {"change_id": str(change_id), "product_id": id, "message": "已生成修改提案，请查看审批卡片。"}

    return propose_product_update
