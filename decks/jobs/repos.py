import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path

from decks.jobs.models import Run

SCHEMA = """CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL
)"""


class RunRepository:
    """The runs, in one SQLite file. One process writes it."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = asyncio.Lock()  # an older snapshot must not be written after a newer one

    async def save(self, run: Run) -> None:
        # A cancel must not release the lock while the thread still writes.
        await asyncio.shield(self._save(run))

    async def _save(self, run: Run) -> None:
        async with self._lock:
            await self._query(
                "INSERT INTO runs VALUES (?, ?, ?, ?) ON CONFLICT (id) "
                "DO UPDATE SET status = excluded.status, data = excluded.data",
                (run.id, run.project_id, run.status, run.model_dump_json()),
            )

    async def latest(self, project_id: str) -> Run | None:
        async with self._lock:  # a shielded save of a stopped run can still be writing
            rows = await self._query(
                "SELECT data FROM runs WHERE project_id = ? ORDER BY rowid DESC LIMIT 1",
                (project_id,),
            )
        return Run.model_validate_json(rows[0]) if rows else None

    async def running(self) -> list[Run]:
        rows = await self._query("SELECT data FROM runs WHERE status = ?", ("running",))
        return [Run.model_validate_json(row) for row in rows]

    async def _query(self, sql: str, values: tuple[str, ...]) -> list[str]:
        return await asyncio.to_thread(self._execute, sql, values)

    def _execute(self, sql: str, values: tuple[str, ...]) -> list[str]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as db, db:
            db.execute(SCHEMA)
            return [row[0] for row in db.execute(sql, values)]
