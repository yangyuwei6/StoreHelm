from datetime import datetime
from uuid import UUID

from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool

from ...memory.schemas import Memory, MemoryCategory


class MemoryRepository:
    def __init__(self, pool: AsyncConnectionPool):
        self._pool = pool

    async def list_memories(self) -> list[Memory]:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                """SELECT id, content, category, source_session_id, source_message_at, created_at, updated_at
                   FROM memories
                   ORDER BY (category = 'constraint') DESC, updated_at DESC, id"""
            )
            return [Memory(**row) for row in await cursor.fetchall()]

    async def add(self, conn: AsyncConnection, content: str, category: MemoryCategory,
                  session_id: UUID, received_at: datetime):
        await conn.execute(
            """INSERT INTO memories (content, category, source_session_id, source_message_at)
               VALUES (%s, %s, %s, %s)""",
            (content, category, session_id, received_at),
        )

    async def update(self, conn: AsyncConnection, memory_id: UUID, content: str,
                     category: MemoryCategory, session_id: UUID, received_at: datetime) -> bool:
        cursor = await conn.execute(
            """UPDATE memories SET content = %s, category = %s, source_session_id = %s,
                      source_message_at = %s, updated_at = now()
               WHERE id = %s AND source_message_at < %s""",
            (content, category, session_id, received_at, memory_id, received_at),
        )
        return cursor.rowcount == 1

    async def confirm(self, conn: AsyncConnection, memory_id: UUID, received_at: datetime):
        await conn.execute(
            """UPDATE memories SET source_message_at = %s
               WHERE id = %s AND source_message_at < %s""",
            (received_at, memory_id, received_at),
        )

    async def delete(self, conn: AsyncConnection, memory_id: UUID, received_at: datetime) -> bool:
        cursor = await conn.execute(
            "DELETE FROM memories WHERE id = %s AND source_message_at < %s",
            (memory_id, received_at),
        )
        return cursor.rowcount == 1
