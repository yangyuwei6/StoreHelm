from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage

from .tools import SALES_VIEWS


class SalesMiddleware(AgentMiddleware):
    async def awrap_tool_call(self, request: ToolCallRequest, handler):
        result = await handler(request)
        if request.tool_call["name"] not in SALES_VIEWS or not isinstance(result, ToolMessage):
            return result
        if result.status == "success":
            # 将查询编号写入模型可见的文本，图表仍读取原始结构化结果。
            result.content = f"present_sales source_id: {result.tool_call_id}\n{result.text}"
        return result
