import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from mcp.server.fastmcp import FastMCP

from go_client import GoBackendClient
from tools.inventory import register_inventory_tools
from tools.product import register_product_tools
from tools.sales import register_sales_tools

http = httpx.AsyncClient(base_url=os.getenv("GO_API_URL", "http://127.0.0.1:8080"), timeout=5.0)
api = GoBackendClient(http)


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[GoBackendClient]:
    # 无状态模式下该钩子按请求执行，HTTP 连接池由服务统一管理。
    yield api


mcp = FastMCP(
    "storehelm",
    host="127.0.0.1",
    port=8081,
    stateless_http=True,
    json_response=True,
    lifespan=lifespan,
)
register_product_tools(mcp)
register_sales_tools(mcp)
register_inventory_tools(mcp)


async def main():
    async with http:
        await mcp.run_streamable_http_async()


if __name__ == "__main__":
    asyncio.run(main())
