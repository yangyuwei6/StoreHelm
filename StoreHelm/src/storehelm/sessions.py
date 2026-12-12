from dataclasses import asdict
from uuid import UUID

from .agent.runtime import get_session_messages
from .changes.models import ChangeStore


async def get_session_state(agent, store: ChangeStore, session_id: UUID) -> dict:
    """普通 HTTP 与 SSE 共用同一份会话视图。"""
    return {
        "messages": await get_session_messages(agent, str(session_id)),
        "changes": [asdict(change) for change in await store.for_session(session_id)],
    }
