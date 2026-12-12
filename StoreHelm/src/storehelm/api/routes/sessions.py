from uuid import UUID

from fastapi import APIRouter, HTTPException, Request

from ...sessions import get_session_state
from ...persistence.repositories import sessions

router = APIRouter(prefix="/api/v1/sessions")


@router.get("")
async def list_sessions(request: Request):
    return await sessions.list_sessions(request.app.state.db_pool)


@router.get("/{session_id}")
async def read_session(session_id: UUID, request: Request):
    if not await sessions.session_exists(request.app.state.db_pool, session_id):
        raise HTTPException(404, "会话不存在")
    return await get_session_state(request.app.state.agent, request.app.state.proposal_store, session_id)
