from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command, Overwrite

from ...agent.state import StoreHelmState

MAX_PRODUCT_DETAILS = 200


class ProductMiddleware(AgentMiddleware):
    async def abefore_model(self, state: StoreHelmState, runtime):
        # 等并行工具结果合并后再清理失效项，保留最近读取的商品。
        details = state.get("product_details", {})
        if len(details) <= MAX_PRODUCT_DETAILS and None not in details.values():
            return None
        valid = [(key, value) for key, value in details.items() if value is not None]
        return {"product_details": Overwrite(dict(valid[-MAX_PRODUCT_DETAILS:]))}

    async def aafter_model(self, state: StoreHelmState, runtime):
        # 同批工具互相看不到执行结果，先撤销正在重查的商品快照。
        refreshing = {
            str(call["args"].get("id"))
            for call in state["messages"][-1].tool_calls
            if call["name"] == "get_product_detail"
        }
        details = state.get("product_details", {})
        if refreshing.intersection(details):
            remaining = {key: value for key, value in details.items() if key not in refreshing}
            return {"product_details": Overwrite(remaining)}
        return None

    async def awrap_tool_call(self, request: ToolCallRequest, handler):
        result = await handler(request)
        if request.tool_call["name"] != "get_product_detail" or not isinstance(result, ToolMessage):
            return result

        key = str(request.tool_call["args"].get("id"))
        detail = None
        if result.status == "success" and isinstance(result.artifact, dict):
            data = result.artifact.get("structured_content")
            if isinstance(data, dict) and str(data.get("id")) == key:
                detail = data
        return Command(update={"messages": [result], "product_details": {key: detail}})
