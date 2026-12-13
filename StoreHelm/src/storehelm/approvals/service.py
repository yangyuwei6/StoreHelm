import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Literal
from uuid import UUID

from .models import Change, ExecutionResult
from ..persistence.repositories.changes import ChangeRepository

logger = logging.getLogger(__name__)
type Executor = Callable[[Change], Awaitable[ExecutionResult]]


class ApprovalService:
    def __init__(
        self,
        proposals: ChangeRepository,
        executors: Mapping[str, Executor],
    ):
        self._proposals = proposals
        self._executors = executors

    async def decide(self, change_id: UUID, decision: Literal["approve", "reject"]) -> Change | None:
        if decision == "reject":
            return await self._proposals.decide(change_id, "discarded", "用户已拒绝该提案。")

        proposal = await self._proposals.decide(change_id, "applying", None)
        if proposal is None:
            return None

        execute = self._executors.get(proposal.kind)
        if execute is None:
            return await self._proposals.finish(
                change_id, ExecutionResult("failed", "未注册此类变更的执行函数，本次未执行。")
            )
        try:
            result = await execute(proposal)
        except Exception:
            logger.exception("Change %s execution interrupted", change_id)
            result = ExecutionResult("unknown", "执行结果待核实。")
        return await self._proposals.finish(change_id, result)
