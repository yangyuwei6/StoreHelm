from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime
from uuid import UUID

from langgraph.graph.state import CompiledStateGraph

from ..agent.runtime import stream_turn
from ..memory.queue import MemoryQueue
from ..persistence.repositories.changes import ChangeRepository
from ..persistence.repositories.messages import MessageRepository
from ..persistence.repositories.sessions import SessionRepository


class SessionNotFound(Exception):
    pass


class SessionBusy(Exception):
    pass


class SessionService:
    def __init__(
        self,
        store: SessionRepository,
        changes: ChangeRepository,
        agent: CompiledStateGraph,
        messages: MessageRepository,
        queue: MemoryQueue,
    ):
        self._messages = messages
        self._queue = queue
        self._store = store
        self._changes = changes
        self._agent = agent

    async def list_sessions(self):
        return await self._store.list_sessions()

    @asynccontextmanager
    async def reserve(self, session_id: UUID | None, message: str) -> AsyncIterator[UUID]:
        if session_id is None:
            session_id = await self._store.create()
        elif not await self._store.exists(session_id):
            raise SessionNotFound

        async with self._store.lock(session_id) as acquired:
            if not acquired:
                raise SessionBusy
            await self._store.touch(session_id, message[:80])
            yield session_id

    async def stream(self, session_id: UUID, message: str, received_at: datetime) -> AsyncIterator[tuple[str, dict]]:
        await self._messages.save_user(session_id, message, received_at)
        replies = []
        async for event in stream_turn(self._agent, str(session_id), message, received_at, replies):
            yield event
        await self._messages.save_reply(session_id, replies)
        self._queue.submit(session_id)

    async def read(self, session_id: UUID) -> dict:
        if not await self._store.exists(session_id):
            raise SessionNotFound
        return await self.snapshot(session_id)

    async def snapshot(self, session_id: UUID) -> dict:
        """历史会话与流式响应共用同一份会话视图。"""
        return {
            "messages": await self._messages.history(session_id),
            "changes": [asdict(change) for change in await self._changes.for_session(session_id)],
        }
