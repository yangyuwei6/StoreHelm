from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal, Protocol
from uuid import UUID

type Values = dict[str, Any]
type Outcome = Literal["applied", "conflict", "failed", "unknown"]
type Status = Literal["pending", "applying", "rejected", "superseded"] | Outcome


@dataclass(frozen=True)
class Change:
    change_id: UUID
    session_id: UUID
    kind: str
    target_id: str
    target_name: str
    before_values: Values
    after_values: Values
    status: Status = "pending"
    result: str | None = None
    created_at: datetime | None = None
    expected_version: int | None = None
    note: str | None = None


@dataclass(frozen=True)
class ExecutionResult:
    status: Outcome
    message: str | None = None


class ChangeStore(Protocol):
    async def save(self, change: Change, replaces: UUID | None) -> None: ...
    async def decide(self, change_id: UUID, status: Literal["applying", "rejected"]) -> Change | None: ...
    async def finish(self, change_id: UUID, result: ExecutionResult) -> Change | None: ...
    async def for_session(self, session_id: UUID) -> list[Change]: ...
    async def pending_for_session(self, session_id: UUID) -> list[Change]: ...
    async def get(self, session_id: UUID, change_id: UUID) -> Change | None: ...
