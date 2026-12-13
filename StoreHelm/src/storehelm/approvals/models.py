from dataclasses import dataclass
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

type Values = dict[str, Any]
type Outcome = Literal["applied", "failed", "unknown"]
type ChangeStatus = Literal["pending", "applying", "discarded"] | Outcome


@dataclass(frozen=True)
class Change:
    change_id: UUID
    session_id: UUID
    kind: str
    target_id: str
    target_name: str
    before_values: Values
    after_values: Values
    status: ChangeStatus = "pending"
    result: str | None = None
    created_at: datetime | None = None
    expected_version: int | None = None
    note: str | None = None


@dataclass(frozen=True)
class ExecutionResult:
    status: Outcome
    message: str | None = None
