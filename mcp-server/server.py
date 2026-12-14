import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from mcp.server.fastmcp import FastMCP

from go_client import GoBackendClient
from tools.product import register_product_tools
from tools.sales import register_sales_tools


@asynccontextmanager
async def lifespan(_server: FastMCP) -> AsyncIterator[GoBackendClient]:
    base_url = os.getenv("GO_API_URL", "http://127.0.0.1:8080")
    async with httpx.AsyncClient(base_url=base_url, timeout=5.0) as http:
        yield GoBackendClient(http)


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


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
