import logging
from datetime import datetime
from zoneinfo import ZoneInfo

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ToolCallRequest, dynamic_prompt
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langgraph.errors import GraphBubbleUp, is_invalid_resume

from .state import StoreHelmState

logger = logging.getLogger(__name__)


@dynamic_prompt
def with_beijing_time(request: ModelRequest) -> str:
    """每次模型调用时更新相对日期的参考时间，不写入会话消息。"""
    now = datetime.now(ZoneInfo("Asia/Shanghai"))
    weekday = "一二三四五六日"[now.weekday()]
    return f"{request.system_prompt}\n\n当前北京时间 {now:%Y-%m-%d %H:%M}，星期{weekday}。"


class ToolRoundLimitMiddleware(AgentMiddleware):
    """一次模型回复中的并行工具调用合计为一轮。"""

    def __init__(self, max_rounds: int):
        self.max_rounds = max_rounds

    async def aafter_model(self, state: StoreHelmState, runtime):
        reply = state["messages"][-1]
        if not reply.tool_calls:
            return None
        rounds = state.get("tool_rounds", 0)
        if rounds >= self.max_rounds:
            # 收尾时即使模型仍返回工具调用，也不能交给工具节点执行。
            text = reply.text or "已达到工具调用轮数上限，未能生成完整回答。"
            return {"messages": [AIMessage(id=reply.id, content=text)]}
        return {"tool_rounds": rounds + 1}

    async def awrap_model_call(self, request: ModelRequest, handler):
        if request.state.get("tool_rounds", 0) >= self.max_rounds:
            request = request.override(
                tools=[],
                system_message=SystemMessage(
                    f"{request.system_prompt}\n\n本次工具调用轮数已达上限。"
                    "请根据已有结果直接回答，明确说明尚未完成或无法确认的部分。"
                ),
            )
        return await handler(request)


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
