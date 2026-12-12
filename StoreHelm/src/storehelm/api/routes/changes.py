from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

router = APIRouter(prefix="/api/v1/changes")


class Decision(BaseModel):
    decision: Literal["approve", "reject"]


@router.post("/{change_id}/decision")
async def decide(change_id: UUID, body: Decision, request: Request):
    change = await request.app.state.approvals.decide(change_id, body.decision)
    if change is None:
        raise HTTPException(409, "提案不存在或已处理，请刷新状态")
    return change
