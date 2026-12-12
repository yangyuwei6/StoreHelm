import logging
from collections.abc import Awaitable, Callable, Mapping
from typing import Literal
from uuid import UUID

from .models import Change, ChangeStore, ExecutionResult

logger = logging.getLogger(__name__)


class ApprovalService:
    def __init__(
        self,
        proposals: ChangeStore,
        executors: Mapping[str, Callable[[Change], Awaitable[ExecutionResult]]],
    ):
        self._proposals = proposals
        self._executors = executors

    async def decide(self, change_id: UUID, decision: Literal["approve", "reject"]) -> Change | None:
        approved = decision == "approve"
        proposal = await self._proposals.decide(change_id, "applying" if approved else "rejected")
        if proposal is None or not approved:
            return proposal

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
