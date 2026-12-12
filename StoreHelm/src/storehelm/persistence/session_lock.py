from contextlib import asynccontextmanager
from uuid import UUID

from psycopg import AsyncConnection


@asynccontextmanager
async def session_lock(dsn: str, session_id: UUID):
    """独占连接持续到流式响应结束，断开连接时 PostgreSQL 释放锁。"""
    async with await AsyncConnection.connect(dsn, autocommit=True) as conn:
        cursor = await conn.execute(
            "SELECT pg_try_advisory_lock(hashtextextended(%s, 0))", (str(session_id),)
        )
        yield (await cursor.fetchone())[0]
