from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool

from .models import ChangeStore


def build_pending_tool(store: ChangeStore) -> BaseTool:
    @tool
    async def get_pending_changes(runtime: ToolRuntime) -> dict:
        """列出当前会话仍待审批的提案及修改前后的内容，最新提案在前。"""
        session_id = UUID(runtime.config["configurable"]["thread_id"])
        pending = await store.pending_for_session(session_id)
        return {
            "changes": [
                {
                    "change_id": str(change.change_id),
                    "kind": change.kind,
                    "target_id": change.target_id,
                    "target_name": change.target_name,
                    "note": change.note,
                    "before_values": change.before_values,
                    "after_values": change.after_values,
                }
                for change in pending
            ]
        }

    return get_pending_changes


def build_status_tool(store: ChangeStore) -> BaseTool:
    @tool
    async def get_change_status(change_id: UUID, runtime: ToolRuntime) -> dict:
        """查询当前会话中一份提案的最新审批及执行状态。"""
        session_id = UUID(runtime.config["configurable"]["thread_id"])
        change = await store.get(session_id, change_id)
        if change is None:
            return {"error": "当前会话中没有该提案。"}
        return {"change_id": str(change_id), "status": change.status, "note": change.note, "result": change.result}

    return get_change_status
