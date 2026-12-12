from uuid import UUID

from psycopg_pool import AsyncConnectionPool


async def create_session(pool: AsyncConnectionPool):
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "INSERT INTO conversations DEFAULT VALUES RETURNING session_id, title"
        )
        return await cursor.fetchone()


async def list_sessions(pool: AsyncConnectionPool):
    async with pool.connection() as conn:
        cursor = await conn.execute(
            "SELECT session_id, title FROM conversations "
            "ORDER BY COALESCE(updated_at, created_at) DESC, session_id"
        )
        return await cursor.fetchall()


async def session_exists(pool: AsyncConnectionPool, session_id: UUID):
    async with pool.connection() as conn:
        cursor = await conn.execute("SELECT 1 FROM conversations WHERE session_id = %s", (session_id,))
        return await cursor.fetchone() is not None


async def touch_session(pool: AsyncConnectionPool, session_id: UUID, title: str | None):
    async with pool.connection() as conn:
        await conn.execute(
            "UPDATE conversations SET title = COALESCE(title, %s), updated_at = now() WHERE session_id = %s",
            (title, session_id),
        )
