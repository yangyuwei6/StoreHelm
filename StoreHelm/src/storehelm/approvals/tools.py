from uuid import UUID

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool

from ..persistence.repositories.changes import ChangeRepository


def build_pending_tool(store: ChangeRepository) -> BaseTool:
    @tool
    async def get_pending_changes(runtime: ToolRuntime) -> dict:
        """查询当前会话的待审提案，按创建时间倒序返回提案 ID、目标、理由和变更前后的值。"""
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


def build_status_tool(store: ChangeRepository) -> BaseTool:
    @tool
    async def get_change_status(change_id: UUID, runtime: ToolRuntime) -> dict | ToolMessage:
        """用 change_id 查询当前会话中单份提案的最新状态、提案理由和执行结果。仅 applied 表示写入成功。"""
        session_id = UUID(runtime.config["configurable"]["thread_id"])
        change = await store.get(session_id, change_id)
        if change is None:
            return ToolMessage(content="当前会话中没有该提案。", tool_call_id=runtime.tool_call_id, status="error")
        return {"change_id": str(change_id), "status": change.status, "note": change.note, "result": change.result}

    return get_change_status
