from langchain.agents.middleware import AgentMiddleware, ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.types import Command, Overwrite

from ...agent.state import StoreHelmState

MAX_PRODUCT_VERSIONS = 200


class ProductMiddleware(AgentMiddleware):
    async def abefore_model(self, state: StoreHelmState, runtime):
        # 等并行工具结果合并后再清理失效项，保留最近读取的商品。
        versions = state.get("product_versions", {})
        if len(versions) <= MAX_PRODUCT_VERSIONS and None not in versions.values():
            return None
        valid = [(key, value) for key, value in versions.items() if value is not None]
        return {"product_versions": Overwrite(dict(valid[-MAX_PRODUCT_VERSIONS:]))}

    async def aafter_model(self, state: StoreHelmState, runtime):
        # 同批工具互相看不到执行结果，先撤销正在重查的商品版本。
        refreshing = {
            str(call["args"].get("id"))
            for call in state["messages"][-1].tool_calls
            if call["name"] == "get_product_detail"
        }
        versions = state.get("product_versions", {})
        if refreshing.intersection(versions):
            remaining = {key: value for key, value in versions.items() if key not in refreshing}
            return {"product_versions": Overwrite(remaining)}
        return None

    async def awrap_tool_call(self, request: ToolCallRequest, handler):
        result = await handler(request)
        if request.tool_call["name"] != "get_product_detail" or not isinstance(result, ToolMessage):
            return result

        key = str(request.tool_call["args"].get("id"))
        version = None
        if result.status == "success" and isinstance(result.artifact, dict):
            data = result.artifact.get("structured_content")
            if isinstance(data, dict) and str(data.get("id")) == key:
                value = data.get("version")
                if type(value) is int and value > 0:
                    version = value
        return Command(update={"messages": [result], "product_versions": {key: version}})
