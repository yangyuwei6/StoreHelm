import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api.changes import router as changes_router
from .api.chat import router as chat_router
from .api.sessions import router as sessions_router
from .bootstrap import build_services
from .config import RESOURCE_ROOT, load_settings
from .integrations.mcp import open_mcp_tools
from .persistence.database import create_postgres_pool


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = load_settings()
    async with (
        create_postgres_pool(settings.postgres_dsn) as pool,
        open_mcp_tools(settings.mcp_url) as tools,
    ):
        app.state.sessions, app.state.approvals, queue = await build_services(settings, pool, tools)
        worker = asyncio.create_task(queue.run(), name="memory-consumer")
        try:
            yield
        finally:
            queue.close()
            try:
                await asyncio.wait_for(worker, timeout=10)
            except TimeoutError:
                logging.getLogger(__name__).warning("Memory queue shutdown timed out")


app = FastAPI(lifespan=lifespan)
app.include_router(sessions_router)
app.include_router(chat_router)
app.include_router(changes_router)
frontend_dir = RESOURCE_ROOT / "frontend"
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000))
    # Psycopg 的异步连接在 Windows 上需要 SelectorEventLoop。
    asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
