import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints

from ...agent.runtime import stream_turn
from ...persistence.repositories import sessions
from ...persistence.session_lock import session_lock
from ...sessions import get_session_state


router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


async def reserve_session(body: ChatMessage, request: Request) -> AsyncIterator[UUID]:
    pool = request.app.state.db_pool
    session_id = body.session_id
    if session_id is None:
        session_id = (await sessions.create_session(pool))["session_id"]
    elif not await sessions.session_exists(pool, session_id):
        raise HTTPException(404, "会话不存在")

    async with session_lock(request.app.state.postgres_dsn, session_id) as acquired:
        if not acquired:
            raise HTTPException(409, "该会话正在执行")
        yield session_id


@router.post("/chat")
async def chat(body: ChatMessage, request: Request,
               session_id: Annotated[UUID, Depends(reserve_session)]):
    agent = request.app.state.agent
    await sessions.touch_session(request.app.state.db_pool, session_id, body.message[:80])

    async def events():
        yield f'event: session\ndata: {json.dumps({"session_id": str(session_id)})}\n\n'
        try:
            async for text in stream_turn(agent, str(session_id), body.message):
                yield f'event: token\ndata: {json.dumps({"text": text}, ensure_ascii=False)}\n\n'
            payload = await get_session_state(agent, request.app.state.proposal_store, session_id)
            yield f"event: done\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"
        except Exception:
            logger.exception("Session %s failed", session_id)
            yield 'event: error\ndata: {"detail":"Agent 执行失败"}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
