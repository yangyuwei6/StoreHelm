from typing import Literal
from uuid import UUID

from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from ...approvals.models import Change, ExecutionResult


class ChangeRepository:
    def __init__(self, pool: AsyncConnectionPool):
        self._pool = pool

    async def save(self, change: Change, replaces: UUID | None = None) -> Change:
        values = (
            change.change_id, change.session_id, change.kind, change.target_id, change.target_name,
            Jsonb(change.before_values), Jsonb(change.after_values), change.expected_version, change.note,
        )
        async with self._pool.connection() as conn, conn.transaction():
            inserted = await conn.execute(
                """INSERT INTO changes
                   (change_id, session_id, kind, target_id, target_name, before_values, after_values, expected_version, note)
                   VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (change_id) DO NOTHING RETURNING *""",
                values,
            )
            row = await inserted.fetchone()
            if row is None:
                # 重放只读取同一份提案的真实状态，不重复执行替换。
                existing = await conn.execute(
                    """SELECT * FROM changes WHERE change_id=%s AND session_id=%s AND kind=%s AND target_id=%s
                       AND target_name=%s AND before_values=%s AND after_values=%s
                       AND expected_version IS NOT DISTINCT FROM %s AND note IS NOT DISTINCT FROM %s""",
                    values,
                )
                row = await existing.fetchone()
                if row is None:
                    raise ValueError("该调用编号已用于其他提案，请核对已有提案。")
                return Change(**row)

            if replaces:
                updated = await conn.execute(
                    """UPDATE changes SET status='discarded', result='该提案已被新提案替换。'
                       WHERE change_id=%s
                       AND session_id=%s AND kind=%s AND target_id=%s AND status='pending'""",
                    (replaces, change.session_id, change.kind, change.target_id),
                )
                if not updated.rowcount:
                    raise ValueError("原提案无法替换，请查看最新状态。")
            return Change(**row)

    async def for_session(self, session_id: UUID) -> list[Change]:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "SELECT * FROM changes WHERE session_id=%s ORDER BY created_at, change_id",
                (session_id,),
            )
            return [Change(**row) for row in await cursor.fetchall()]

    async def pending_for_session(self, session_id: UUID) -> list[Change]:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                """SELECT * FROM changes WHERE session_id=%s AND status='pending'
                   ORDER BY created_at DESC, change_id DESC""",
                (session_id,),
            )
            return [Change(**row) for row in await cursor.fetchall()]

    async def decide(
        self, change_id: UUID, status: Literal["applying", "discarded"], result: str | None
    ) -> Change | None:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "UPDATE changes SET status=%s, result=%s WHERE change_id=%s AND status='pending' RETURNING *",
                (status, result, change_id),
            )
            row = await cursor.fetchone()
            return Change(**row) if row else None

    async def finish(self, change_id: UUID, result: ExecutionResult) -> Change | None:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "UPDATE changes SET status=%s,result=%s WHERE change_id=%s AND status='applying' RETURNING *",
                (result.status, result.message, change_id),
            )
            row = await cursor.fetchone()
            return Change(**row) if row else None

    async def get(self, session_id: UUID, change_id: UUID) -> Change | None:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "SELECT * FROM changes WHERE session_id=%s AND change_id=%s",
                (session_id, change_id),
            )
            row = await cursor.fetchone()
            return Change(**row) if row else None
