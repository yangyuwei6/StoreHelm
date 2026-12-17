from typing import Annotated
from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import Command
from pydantic import Field

from ...agent.state import StoreHelmState
from .proposals import ProductProposalService, SnapshotError
from .schemas import ProductContentChanges


def build_proposal_tool(service: ProductProposalService) -> BaseTool:
    @tool
    async def propose_product_update(
        id: Annotated[int, Field(gt=0)],
        changes: ProductContentChanges,
        runtime: ToolRuntime[None, StoreHelmState],
        replaces_change_id: UUID | None = None,
        note: Annotated[str | None, Field(description="用一句话说明修改依据，展示在审批卡片上")] = None,
    ):
        """为当前会话已查过详情的商品创建待审提案。自动核对版本，返回 change_id，不直接写入商品。

        id 使用商品主记录 ID。修订时将原待审提案 ID 传给 replaces_change_id，
        changes 包含修订后仍需修改的全部字段。
        """
        version = runtime.state.get("product_versions", {}).get(str(id))
        if version is None:
            return ToolMessage(
                content="请先调用 get_product_detail，收到该商品的详情后再创建提案。",
                tool_call_id=runtime.tool_call_id,
                status="error",
            )
        try:
            change = await service.create(
                UUID(runtime.config["configurable"]["thread_id"]),
                runtime.tool_call_id,
                id,
                version,
                changes,
                replaces=replaces_change_id,
                note=note,
            )
        except SnapshotError as exc:
            error = ToolMessage(content=str(exc), tool_call_id=runtime.tool_call_id, status="error")
            return Command(update={"messages": [error], "product_versions": {str(id): None}})
        except ValueError as exc:
            return ToolMessage(content=str(exc), tool_call_id=runtime.tool_call_id, status="error")
        return {
            "change_id": str(change.change_id),
            "product_id": id,
            "status": change.status,
            "message": change.result or ("请查看审批卡片。" if change.status == "pending" else change.status),
        }

    return propose_product_update
