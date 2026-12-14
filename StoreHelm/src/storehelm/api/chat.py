import json
import logging
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, StringConstraints

from ..sessions.service import SessionBusy, SessionNotFound


router = APIRouter(prefix="/api/v1")
logger = logging.getLogger(__name__)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    session_id: UUID | None = None
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


async def reserve_session(body: ChatMessage, request: Request) -> AsyncIterator[UUID]:
    request.state.received_at = datetime.now(UTC)
    try:
        async with request.app.state.sessions.reserve(body.session_id, body.message) as session_id:
            yield session_id
    except SessionNotFound as exc:
        raise HTTPException(404, "会话不存在") from exc
    except SessionBusy as exc:
        raise HTTPException(409, "该会话正在执行") from exc


@router.post("/chat")
async def chat(
    body: ChatMessage,
    request: Request,
    session_id: Annotated[UUID, Depends(reserve_session)],
):
    sessions = request.app.state.sessions

    async def events():
        yield f'event: session\ndata: {json.dumps({"session_id": str(session_id)})}\n\n'
        try:
            async for text in sessions.stream(session_id, body.message, request.state.received_at):
                yield f'event: token\ndata: {json.dumps({"text": text}, ensure_ascii=False)}\n\n'
            payload = await sessions.snapshot(session_id)
            yield f"event: done\ndata: {json.dumps(payload, ensure_ascii=False, default=str)}\n\n"
        except Exception:
            logger.exception("Session %s failed", session_id)
            yield 'event: error\ndata: {"detail":"Agent 执行失败"}\n\n'

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
