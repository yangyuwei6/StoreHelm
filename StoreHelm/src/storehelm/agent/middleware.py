import logging

from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.errors import GraphBubbleUp, is_invalid_resume

logger = logging.getLogger(__name__)


class ToolErrorMiddleware(AgentMiddleware):
    async def awrap_tool_call(self, request: ToolCallRequest, handler):
        try:
            return await handler(request)
        except GraphBubbleUp:
            raise
        except Exception as exc:
            if is_invalid_resume(exc):
                raise
            call = request.tool_call
            logger.exception("Tool %s failed", call["name"])
            return ToolMessage(
                content=f"工具 {call['name']} 执行失败，暂时无法完成该操作。",
                name=call["name"],
                tool_call_id=call["id"],
                status="error",
            )
