from contextlib import asynccontextmanager
from uuid import UUID

from psycopg import AsyncConnection
from psycopg_pool import AsyncConnectionPool


class SessionRepository:
    def __init__(self, pool: AsyncConnectionPool, dsn: str):
        self._pool = pool
        self._dsn = dsn

    @asynccontextmanager
    async def lock(self, session_id: UUID):
        """独占连接持续到流式响应结束，断开连接时 PostgreSQL 释放锁。"""
        async with await AsyncConnection.connect(self._dsn, autocommit=True) as conn:
            cursor = await conn.execute(
                "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (str(session_id),)
            )
            yield (await cursor.fetchone())[0]

    async def create(self) -> UUID:
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "INSERT INTO sessions DEFAULT VALUES RETURNING session_id"
            )
            return (await cursor.fetchone())["session_id"]

    async def list_sessions(self):
        async with self._pool.connection() as conn:
            cursor = await conn.execute(
                "SELECT session_id, title FROM sessions "
                "ORDER BY COALESCE(updated_at, created_at) DESC, session_id"
            )
            return await cursor.fetchall()

    async def exists(self, session_id: UUID):
        async with self._pool.connection() as conn:
            cursor = await conn.execute("SELECT 1 FROM sessions WHERE session_id = %s", (session_id,))
            return await cursor.fetchone() is not None

    async def advance_watermark(self, conn: AsyncConnection, session_id: UUID, message_id: int):
        cursor = await conn.execute(
            "UPDATE sessions SET memory_watermark = %s WHERE session_id = %s",
            (message_id, session_id),
        )
        if not cursor.rowcount:
            raise LookupError(session_id)

    async def touch(self, session_id: UUID, title: str | None):
        async with self._pool.connection() as conn:
            await conn.execute(
                "UPDATE sessions SET title = COALESCE(title, %s), updated_at = now() WHERE session_id = %s",
                (title, session_id),
            )
