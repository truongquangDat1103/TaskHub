from collections.abc import AsyncIterator
from typing import Any

from fastapi import Request
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine


def create_database_engine(database_url: str) -> AsyncEngine:
    connect_args: dict[str, Any] = {}
    if database_url.startswith("postgresql+asyncpg:"):
        connect_args["timeout"] = 10
        connect_args["server_settings"] = {"timezone": "UTC"}
    engine = create_async_engine(
        database_url,
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args=connect_args,
    )
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine.sync_engine, "connect")
        def enable_foreign_keys(connection: Any, _connection_record: Any) -> None:
            cursor = connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.session_factory() as session, session.begin():
        yield session
