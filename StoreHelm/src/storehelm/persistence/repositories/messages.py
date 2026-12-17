from datetime import datetime
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from ...memory.schemas import Message


class MessageRepository:
    def __init__(self, pool: AsyncConnectionPool):
        self._pool = pool

    async def append(
        self,
        conn: AsyncConnection,
        session_id: UUID,
        role: str,
        text: str | None = None,
        *,
        view: dict | None = None,
        received_at: datetime | None = None,
    ) -> int:
        cursor = await conn.execute(
            """INSERT INTO messages (session_id, role, content, view, received_at)
               VALUES (%s, %s, %s, %s, %s) RETURNING id""",
            (session_id, role, text, Jsonb(view) if view is not None else None, received_at),
        )
        return (await cursor.fetchone())["id"]

    async def save_user(self, session_id: UUID, text: str, received_at: datetime):
        async with self._pool.connection() as conn:
            await self.append(conn, session_id, "user", text, received_at=received_at)

    async def save_reply(self, session_id: UUID, replies: list[dict]):
        async with self._pool.connection() as conn, conn.transaction():
            for reply in replies:
                await self.append(conn, session_id, **reply)

    async def history(self, session_id: UUID) -> list[dict]:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "SELECT role, content, view FROM messages WHERE session_id = %s ORDER BY id",
                (session_id,),
            )
            result = []
            for row in await cursor.fetchall():
                if row["role"] == "ui":
                    result.append({"role": "ui", **row["view"]})
                else:
                    role = "assistant" if row["role"] == "commentary" else row["role"]
                    result.append({"role": role, "text": row["content"]})
            return result

    async def unprocessed(self, session_id: UUID) -> list[Message]:
        """仅读取用户原话和普通回复，工具调用附言与图表只用于展示。"""
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                """SELECT m.id, m.role, m.content AS text, m.received_at
                   FROM messages m JOIN sessions s USING (session_id)
                   WHERE m.session_id = %s AND m.id > s.memory_watermark
                     AND m.role IN ('user', 'assistant')
                   ORDER BY m.id""",
                (session_id,),
            )
            return [Message(**row) for row in await cursor.fetchall()]

    async def pending_sessions(self) -> list[UUID]:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                """SELECT s.session_id FROM sessions s WHERE EXISTS (
                       SELECT 1 FROM messages m WHERE m.session_id = s.session_id
                         AND m.id > s.memory_watermark AND m.role IN ('user', 'assistant')
                   )"""
            )
            return [row["session_id"] for row in await cursor.fetchall()]
