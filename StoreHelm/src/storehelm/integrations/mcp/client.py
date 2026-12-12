from typing import Any
from uuid import uuid4

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient


async def load_mcp_tools(url: str) -> dict[str, BaseTool]:
    client = MultiServerMCPClient(
        {
            "storehelm": {
                "url": url,
                "transport": "http",
            },
        }
    )
    return {tool.name: tool for tool in await client.get_tools()}


async def call_tool(tool: BaseTool, **args: Any) -> dict[str, Any]:
    """使用 ToolCall 保留 MCP 返回的结构化数据。"""
    result = await tool.ainvoke(
        {"type": "tool_call", "id": uuid4().hex, "name": tool.name, "args": args}
    )
    if result.status != "success":
        raise ValueError(f"{tool.name} failed")
    content = (result.artifact or {}).get("structured_content")
    if not isinstance(content, dict):
        raise ValueError(f"{tool.name} returned no structured data")
    return content
