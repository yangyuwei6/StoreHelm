import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic
from uuid import UUID

from .schemas import Message

logger = logging.getLogger(__name__)


@dataclass
class Pending:
    messages: list[Message]
    first: float
    due: float


class MemoryQueue:
    """同一事件循环内，每个会话只保留最新的待处理快照。"""

    def __init__(self, consume: Callable[[UUID, list[Message]], Awaitable[None]]):
        self._consume = consume
        self._pending: dict[UUID, Pending] = {}
        self._wake = asyncio.Event()
        self._closing = False

    def submit(self, thread_id: UUID, messages: list[Message]):
        if self._closing:
            return
        now = monotonic()
        previous = self._pending.get(thread_id)
        first = previous.first if previous else now
        self._pending[thread_id] = Pending(messages, first, min(now + 30, first + 120))
        self._wake.set()

    async def run(self):
        while self._pending or not self._closing:
            self._wake.clear()
            if not self._pending:
                await self._wake.wait()
                continue

            thread_id, job = min(self._pending.items(), key=lambda item: item[1].due)
            delay = job.due - monotonic()
            if delay > 0 and not self._closing:
                try:
                    await asyncio.wait_for(self._wake.wait(), delay)
                except TimeoutError:
                    pass
                continue

            del self._pending[thread_id]
            try:
                await self._consume(thread_id, job.messages)
            except Exception as exc:
                logger.warning("Memory extraction failed for %s: %s", thread_id, type(exc).__name__)

    def close(self):
        self._closing = True
        self._wake.set()
