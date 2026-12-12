from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from ..config.settings import PROJECT_ROOT


def create_postgres_pool(dsn: str) -> AsyncConnectionPool:
    return AsyncConnectionPool(
        conninfo=dsn,
        open=False,
        min_size=1,
        max_size=5,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
    )


async def setup_tables(pool: AsyncConnectionPool) -> None:
    migrations = PROJECT_ROOT / "migrations"
    async with pool.connection() as conn, conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(724021841)")
        for migration in sorted(migrations.glob("*.sql")):
            await conn.execute(migration.read_text(encoding="utf-8"), prepare=False)
