from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from ..sessions.service import SessionNotFound

router = APIRouter(prefix="/api/v1/sessions")


@router.get("")
async def list_sessions(request: Request):
    return await request.app.state.sessions.list_sessions()


@router.get("/{session_id}")
async def read_session(session_id: UUID, request: Request):
    try:
        return await request.app.state.sessions.read(session_id)
    except SessionNotFound as exc:
        raise HTTPException(404, "会话不存在") from exc
