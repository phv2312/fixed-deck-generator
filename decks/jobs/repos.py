import asyncio
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

from decks.jobs.models import ORCHESTRATOR, Message, Question, Run
from decks.programs.models import Program

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, project_id TEXT NOT NULL, recipient TEXT NOT NULL,
    key TEXT NOT NULL, body TEXT NOT NULL, acked INTEGER NOT NULL DEFAULT 0,
    UNIQUE (project_id, key)
);
CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS programs (
    id TEXT PRIMARY KEY, project_id TEXT NOT NULL, status TEXT NOT NULL, data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS wakes (project_id TEXT PRIMARY KEY, count INTEGER NOT NULL);
"""


class SqliteRepository:
    """A part of one SQLite file. One process writes it."""

    def __init__(self, path: Path) -> None:
        self._path = path

    async def _query(self, sql: str, *values: object) -> list[tuple[Any, ...]]:
        return await asyncio.to_thread(self._execute, sql, values)

    def _execute(self, sql: str, values: tuple[object, ...]) -> list[tuple[Any, ...]]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path)) as db, db:
            db.executescript(SCHEMA)
            return list(db.execute(sql, values))


class RunRepository(SqliteRepository):
    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self._lock = asyncio.Lock()  # an older snapshot must not be written after a newer one

    async def save(self, run: Run) -> None:
        # A cancel must not release the lock while the thread still writes.
        await asyncio.shield(self._save(run))

    async def _save(self, run: Run) -> None:
        async with self._lock:
            await self._query(
                "INSERT INTO runs VALUES (?, ?, ?, ?) ON CONFLICT (id) "
                "DO UPDATE SET status = excluded.status, data = excluded.data",
                run.id,
                run.project_id,
                run.status,
                run.model_dump_json(),
            )

    async def latest(self, project_id: str) -> Run | None:
        async with self._lock:  # a shielded save of a stopped run can still be writing
            rows = await self._query(
                "SELECT data FROM runs WHERE project_id = ? ORDER BY rowid DESC LIMIT 1",
                project_id,
            )
        return Run.model_validate_json(rows[0][0]) if rows else None

    async def running(self) -> list[Run]:
        rows = await self._query("SELECT data FROM runs WHERE status = 'running'")
        return [Run.model_validate_json(row[0]) for row in rows]


class ProgramRepository(SqliteRepository):
    def __init__(self, path: Path) -> None:
        super().__init__(path)
        self._lock = asyncio.Lock()  # as for the runs: no older snapshot after a newer one

    async def save(self, program: Program) -> None:
        await asyncio.shield(self._save(program))

    async def _save(self, program: Program) -> None:
        async with self._lock:
            await self._query(
                "INSERT INTO programs VALUES (?, ?, ?, ?) ON CONFLICT (id) "
                "DO UPDATE SET status = excluded.status, data = excluded.data",
                program.id,
                program.project_id,
                program.status,
                program.model_dump_json(),
            )

    async def latest(self, project_id: str) -> Program | None:
        async with self._lock:
            rows = await self._query(
                "SELECT data FROM programs WHERE project_id = ? ORDER BY rowid DESC LIMIT 1",
                project_id,
            )
        return Program.model_validate_json(rows[0][0]) if rows else None

    async def active(self) -> list[Program]:
        rows = await self._query(
            "SELECT data FROM programs WHERE status IN ('writing', 'running', 'waiting')"
        )
        return [Program.model_validate_json(row[0]) for row in rows]


class InboxRepository(SqliteRepository):
    """Messages that are delivered at least once: a reader acks each one after it handled it."""

    async def post(self, project_id: str, recipient: str, *, key: str, body: str) -> None:
        """Store a message. A second message with the same key is dropped."""
        await self._query(
            "INSERT OR IGNORE INTO messages (project_id, recipient, key, body) VALUES (?, ?, ?, ?)",
            project_id,
            recipient,
            key,
            body,
        )

    async def pending(self, project_id: str, recipient: str) -> list[Message]:
        rows = await self._query(
            "SELECT id, body, key FROM messages "
            "WHERE project_id = ? AND recipient = ? AND NOT acked ORDER BY id",
            project_id,
            recipient,
        )
        return [Message(id=row[0], body=row[1], key=row[2]) for row in rows]

    async def projects_with(self, recipient: str) -> list[str]:
        rows = await self._query(
            "SELECT DISTINCT project_id FROM messages WHERE recipient = ? AND NOT acked", recipient
        )
        return [row[0] for row in rows]

    async def ack(self, ids: list[int]) -> None:
        for message_id in ids:
            await self._query("UPDATE messages SET acked = 1 WHERE id = ?", message_id)

    async def discard(self, project_id: str) -> None:
        """Ack the reports and the words for writers that wait: nothing shall act on them."""
        await self._query(
            "UPDATE messages SET acked = 1 WHERE project_id = ? "
            "AND (recipient = ? OR recipient LIKE 'writer:%')",
            project_id,
            ORCHESTRATOR,
        )

    async def wakes(self, project_id: str) -> int:
        """How often the orchestrator woke since the user last said something."""
        rows = await self._query("SELECT count FROM wakes WHERE project_id = ?", project_id)
        return rows[0][0] if rows else 0

    async def set_wakes(self, project_id: str, count: int) -> None:
        await self._query("INSERT OR REPLACE INTO wakes VALUES (?, ?)", project_id, count)


class QuestionRepository(SqliteRepository):
    async def open(self, project_id: str) -> list[Question]:
        """The questions that wait for an answer, the oldest first."""
        return [q for q in await self._all(project_id) if q.answer is None]

    async def find(self, project_id: str, question_id: str) -> Question | None:
        return next((q for q in await self._all(project_id) if q.id == question_id), None)

    async def save(self, project_id: str, question: Question) -> None:
        await self._query(
            "INSERT INTO questions VALUES (?, ?, ?) ON CONFLICT (id) DO UPDATE SET data = "
            "excluded.data",
            question.id,
            project_id,
            question.model_dump_json(),
        )

    async def close(self, project_id: str, slide_ids: list[str] | None = None) -> None:
        """Dismiss the open questions about ``slide_ids``, or every one of the writers."""
        for question in await self.open(project_id):
            if question.program_id is None and (
                slide_ids is None or question.slide_id in slide_ids
            ):
                await self._dismiss(project_id, question)

    async def close_program(self, project_id: str, program_id: str) -> None:
        for question in await self.open(project_id):
            if question.program_id == program_id:
                await self._dismiss(project_id, question)

    async def _dismiss(self, project_id: str, question: Question) -> None:
        await self.save(project_id, question.model_copy(update={"answer": ""}))

    async def ask(self, project_id: str, question: Question) -> None:
        """Store the question, unless the same one already waits."""
        same = (question.text, question.slide_id)
        if all((q.text, q.slide_id) != same for q in await self.open(project_id)):
            await self.save(project_id, question)

    async def _all(self, project_id: str) -> list[Question]:
        rows = await self._query(
            "SELECT data FROM questions WHERE project_id = ? ORDER BY rowid", project_id
        )
        return [Question.model_validate_json(row[0]) for row in rows]


@dataclass(frozen=True)
class JobStores:
    """What the background writers keep in one file."""

    runs: RunRepository
    inbox: InboxRepository
    questions: QuestionRepository

    @classmethod
    def at(cls, path: Path) -> Self:
        return cls(RunRepository(path), InboxRepository(path), QuestionRepository(path))
