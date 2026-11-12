import asyncio
import threading
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from src.infrastructure.database import core as db_core
from src.infrastructure.database import server_config


@pytest.fixture
def file_database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    url = f"sqlite+aiosqlite:///{(tmp_path / 'app.db').as_posix()}"
    shared = create_async_engine(url)
    monkeypatch.setattr(server_config, "DATABASE_FILE", tmp_path / "app.db")
    monkeypatch.setattr(db_core, "engine", shared)
    yield
    asyncio.run(shared.dispose())


def test_scheduler_thread_does_not_share_the_server_engine(file_database):
    async def job() -> int:
        async with db_core.open_session() as db:
            await asyncio.sleep(0.01)
            return (await db.execute(text("select 1"))).scalar_one()

    results: list[int] = []

    def worker() -> None:
        for _ in range(5):
            results.append(db_core.run_in_isolated_loop(job))

    async def server_loop() -> None:
        for _ in range(50):
            async with db_core.engine.connect() as conn:
                await conn.execute(text("select 1"))
            await asyncio.sleep(0.005)

    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    asyncio.run(server_loop())
    thread.join(timeout=20)

    assert not thread.is_alive()
    assert results == [1] * 5
