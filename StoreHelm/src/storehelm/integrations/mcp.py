import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Any
from uuid import uuid4

import anyio
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

logger = logging.getLogger(__name__)


@asynccontextmanager
async def open_mcp_tools(url: str) -> AsyncIterator[dict[str, BaseTool]]:
    """应用共享一个 MCP 会话。断线后仅为新调用重连，不重放已发送的请求。"""
    client = MultiServerMCPClient({
        "storehelm": {
            "url": url,
            "transport": "http",
            "session_kwargs": {"read_timeout_seconds": timedelta(seconds=10)},
        }
    })
    lock = anyio.Lock()
    pending: set[anyio.CancelScope] = set()
    session = None

    async def serve_session(*, task_status):
        nonlocal session
        # MCP 传输层使用 AnyIO 取消域，连接的创建和释放必须在同一个任务中。
        try:
            async with client.session("storehelm") as connection:
                session = connection
                task_status.started()
                await anyio.sleep_forever()
        except Exception:
            if session is None:
                raise
            logger.warning("MCP session disconnected")
        finally:
            session = None
            # 传输层退出后，仍在等待响应的工具不会再收到结果。
            for scope in pending:
                scope.cancel()

    async def get_session():
        async with lock:
            if session is None:
                await group.start(serve_session)
            return session

    async def invoke(request, _handler):
        # 工具注册后可能发生重连，每次执行都取当前会话。
        connection = await get_session()
        with anyio.CancelScope() as scope:
            pending.add(scope)
            try:
                return await connection.call_tool(request.name, request.args)
            finally:
                pending.remove(scope)
        raise ConnectionError("MCP 连接已断开，无法确认工具执行结果")

    async with anyio.create_task_group() as group:
        tools = await load_mcp_tools(await get_session(), tool_interceptors=[invoke])
        try:
            yield {tool.name: tool for tool in tools}
        finally:
            group.cancel_scope.cancel()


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
