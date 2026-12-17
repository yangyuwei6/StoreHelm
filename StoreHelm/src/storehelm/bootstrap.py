"""装配会话、Agent 和审批服务。各业务模块显式声明可见工具与审批执行器。"""

from langchain.agents.middleware import AgentMiddleware
from langchain.chat_models import init_chat_model
from langchain_core.tools import BaseTool
from psycopg_pool import AsyncConnectionPool

from .agent.factory import build_agent
from .approvals.service import ApprovalService, Executor
from .approvals.tools import build_pending_tool, build_status_tool
from .config import Settings
from .memory.middleware import MemoryMiddleware
from .memory.queue import MemoryQueue
from .memory.service import MemoryService
from .modules import inventory, product, sales
from .persistence.checkpointer import setup_checkpointer
from .persistence.database import setup_tables
from .persistence.message_history import backfill_messages
from .persistence.repositories.changes import ChangeRepository
from .persistence.repositories.messages import MessageRepository
from .persistence.repositories.sessions import SessionRepository
from .sessions.service import SessionService


MODULES = (product, sales, inventory)


def build_capabilities(
    store: ChangeRepository, tools: dict[str, BaseTool]
) -> tuple[list[BaseTool], ApprovalService, list[AgentMiddleware]]:
    agent_tools = [build_pending_tool(store), build_status_tool(store)]
    middleware: list[AgentMiddleware] = []
    executors: dict[str, Executor] = {}
    for module in MODULES:
        visible, handlers, hooks = module.build_module(store, tools)
        if duplicates := executors.keys() & handlers.keys():
            raise ValueError(f"重复注册审批类型 {duplicates}")
        agent_tools.extend(visible)
        executors.update(handlers)
        middleware.extend(hooks)
    return agent_tools, ApprovalService(store, executors), middleware


async def build_services(
    settings: Settings, pool: AsyncConnectionPool, mcp_tools: dict[str, BaseTool]
) -> tuple[SessionService, ApprovalService, MemoryQueue]:
    await setup_tables(pool)
    checkpointer = await setup_checkpointer(pool)
    changes = ChangeRepository(pool)
    sessions = SessionRepository(pool, settings.postgres_dsn)
    tools, approvals, middleware = build_capabilities(changes, mcp_tools)
    extractor = init_chat_model(settings.model, max_retries=0)
    messages = MessageRepository(pool)
    memory = MemoryService(pool, sessions, messages, extractor)
    queue = MemoryQueue(memory.consume)
    middleware.append(MemoryMiddleware(memory))
    agent = build_agent(
        settings.model,
        tools,
        checkpointer=checkpointer,
        max_tool_rounds=settings.max_tool_rounds,
        middleware=middleware,
    )
    await backfill_messages(pool, agent, messages)
    for session_id in await messages.pending_sessions():
        queue.submit(session_id)
    return SessionService(sessions, changes, agent, messages, queue), approvals, queue
