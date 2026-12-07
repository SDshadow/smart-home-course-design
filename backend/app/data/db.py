from collections.abc import AsyncIterator

from sqlalchemy import event, inspect, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.data.models import Base

engine = create_async_engine(
    settings.database_url,
    echo=settings.database_echo,
    pool_pre_ping=True,
)

if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine.sync_engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        """本地 SQLite 打开 WAL 与忙等待，避免命令/自动策略并发写时报 database is locked。"""

        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()

SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


def _migrate_sync(connection: Connection) -> None:
    """补齐老数据库缺少的列（create_all 不会 ALTER 已存在的表）。"""

    inspector = inspect(connection)
    tables = set(inspector.get_table_names())
    if "scenes" in tables:
        columns = {column["name"] for column in inspector.get_columns("scenes")}
        if "condition" not in columns:
            connection.execute(text("ALTER TABLE scenes ADD COLUMN condition JSON"))
            connection.execute(text("UPDATE scenes SET condition = '{}' WHERE condition IS NULL"))


async def init_db() -> None:
    from app.data import seed  # noqa: F401 - imported for side-effect free seeding

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_migrate_sync)

    async with SessionLocal() as session:
        await seed.ensure_seed(session)
        await seed.upgrade_rules(session)


async def dispose_db() -> None:
    await engine.dispose()
