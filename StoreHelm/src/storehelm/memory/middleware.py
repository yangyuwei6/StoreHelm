import logging
from uuid import UUID

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain_core.messages import HumanMessage

from ..agent.state import StoreHelmState
from .queue import MemoryQueue
from .service import MemoryService, filter_messages

logger = logging.getLogger(__name__)


class MemoryMiddleware(AgentMiddleware):
    def __init__(self, service: MemoryService, queue: MemoryQueue):
        self.service = service
        self.queue = queue

    async def abefore_agent(self, state: StoreHelmState, runtime):
        if "memory_snapshot" in state:
            return None
        try:
            return {"memory_snapshot": await self.service.snapshot()}
        except Exception as exc:
            logger.warning(
                "Memory unavailable for %s: %s", runtime.execution_info.thread_id, type(exc).__name__
            )
            return None

    async def awrap_model_call(self, request: ModelRequest, handler):
        if snapshot := request.state.get("memory_snapshot"):
            request = request.override(messages=[HumanMessage(snapshot), *request.messages])
        return await handler(request)

    async def aafter_agent(self, state: StoreHelmState, runtime):
        messages = filter_messages(state["messages"])
        if {m.role for m in messages} == {"user", "assistant"}:
            self.queue.submit(UUID(runtime.execution_info.thread_id), messages)
