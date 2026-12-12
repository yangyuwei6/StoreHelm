import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .agent.factory import build_agent
from .api.routes.changes import router as changes_router
from .api.routes.chat import router as chat_router
from .api.routes.sessions import router as sessions_router
from .bootstrap import build_capabilities
from .config.settings import PROJECT_ROOT, load_settings
from .integrations.mcp.client import load_mcp_tools
from .persistence.checkpointer import setup_checkpointer
from .persistence.repositories.changes import ProposalStore
from .persistence.database import create_postgres_pool, setup_tables


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = load_settings()
    async with create_postgres_pool(settings.postgres_dsn) as pool:
        await setup_tables(pool)
        checkpointer = await setup_checkpointer(pool)
        store = ProposalStore(pool)
        tools, approvals = build_capabilities(store, await load_mcp_tools(settings.mcp_url))
        app.state.agent = build_agent(settings.model, tools, checkpointer=checkpointer)
        app.state.approvals = approvals
        app.state.proposal_store = store
        app.state.db_pool = pool
        app.state.postgres_dsn = settings.postgres_dsn
        yield


app = FastAPI(lifespan=lifespan)
app.include_router(sessions_router)
app.include_router(chat_router)
app.include_router(changes_router)
frontend_dir = PROJECT_ROOT / "frontend"
if frontend_dir.is_dir():
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=8000))
    # Psycopg 的异步连接在 Windows 上需要 SelectorEventLoop。
    asyncio.run(server.serve(), loop_factory=asyncio.SelectorEventLoop)
