"""SQLite typed memory plus vector recall."""

from __future__ import annotations

import json
import sqlite3
import struct
import time
import uuid
from pathlib import Path
from typing import Any, Literal

from open_agent_stack.memory.embeddings import Embedder, cosine

MemoryKind = Literal["fact", "preference", "note"]


class MemoryStore:
    def __init__(self, path: str | Path, embedder: Embedder) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.embedder = embedder
        self._conn = sqlite3.connect(self.path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def close(self) -> None:
        self._conn.close()

    def _init_schema(self) -> None:
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                key TEXT,
                value TEXT NOT NULL,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS embeddings (
                memory_id TEXT PRIMARY KEY,
                text TEXT NOT NULL,
                vector BLOB NOT NULL,
                FOREIGN KEY(memory_id) REFERENCES memories(id)
            );
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                agent TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT,
                payload TEXT,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS approvals (
                id TEXT PRIMARY KEY,
                tool TEXT NOT NULL,
                arguments TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS outbox (
                id TEXT PRIMARY KEY,
                channel TEXT NOT NULL,
                recipient TEXT NOT NULL,
                body TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS routine_runs (
                id TEXT PRIMARY KEY,
                routine_id TEXT NOT NULL,
                status TEXT NOT NULL,
                output TEXT,
                created_at REAL NOT NULL
            );
            """
        )
        self._conn.commit()

    async def remember(
        self,
        value: str,
        kind: MemoryKind = "fact",
        key: str | None = None,
    ) -> dict[str, Any]:
        now = time.time()
        memory_id = str(uuid.uuid4())
        if key:
            existing = self._conn.execute(
                "SELECT id FROM memories WHERE kind = ? AND key = ?", (kind, key)
            ).fetchone()
            if existing:
                memory_id = existing["id"]
                self._conn.execute(
                    "UPDATE memories SET value = ?, updated_at = ? WHERE id = ?",
                    (value, now, memory_id),
                )
            else:
                self._conn.execute(
                    "INSERT INTO memories (id, kind, key, value, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                    (memory_id, kind, key, value, now, now),
                )
        else:
            self._conn.execute(
                "INSERT INTO memories (id, kind, key, value, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (memory_id, kind, key, value, now, now),
            )
        text = f"{kind} {key or ''} {value}".strip()
        vector = (await self.embedder.embed([text]))[0]
        self._conn.execute(
            "INSERT OR REPLACE INTO embeddings (memory_id, text, vector) VALUES (?, ?, ?)",
            (memory_id, text, _pack(vector)),
        )
        self._conn.commit()
        return {"id": memory_id, "kind": kind, "key": key, "value": value}

    def list_memories(self, kind: str | None = None) -> list[dict[str, Any]]:
        if kind:
            rows = self._conn.execute(
                "SELECT * FROM memories WHERE kind = ? ORDER BY updated_at DESC", (kind,)
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM memories ORDER BY updated_at DESC").fetchall()
        return [dict(row) for row in rows]

    async def recall(self, query: str, limit: int = 6) -> list[dict[str, Any]]:
        query_vec = (await self.embedder.embed([query]))[0]
        rows = self._conn.execute(
            """
            SELECT m.id, m.kind, m.key, m.value, e.vector
            FROM memories m JOIN embeddings e ON e.memory_id = m.id
            """
        ).fetchall()
        scored: list[tuple[float, dict[str, Any]]] = []
        for row in rows:
            score = cosine(query_vec, _unpack(row["vector"]))
            scored.append(
                (
                    score,
                    {
                        "id": row["id"],
                        "kind": row["kind"],
                        "key": row["key"],
                        "value": row["value"],
                        "score": round(score, 4),
                    },
                )
            )
        scored.sort(key=lambda item: item[0], reverse=True)
        return [item[1] for item in scored[:limit] if item[0] > 0]

    def create_session(self, agent: str) -> str:
        session_id = str(uuid.uuid4())
        self._conn.execute(
            "INSERT INTO sessions (id, agent, created_at) VALUES (?, ?, ?)",
            (session_id, agent, time.time()),
        )
        self._conn.commit()
        return session_id

    def append_message(self, session_id: str, role: str, content: str | None, payload: dict | None = None) -> None:
        self._conn.execute(
            "INSERT INTO messages (id, session_id, role, content, payload, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), session_id, role, content, json.dumps(payload or {}), time.time()),
        )
        self._conn.commit()

    def session_messages(self, session_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT role, content, payload, created_at FROM messages WHERE session_id = ? ORDER BY created_at",
            (session_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def create_approval(self, tool: str, arguments: dict[str, Any]) -> str:
        approval_id = str(uuid.uuid4())
        self._conn.execute(
            "INSERT INTO approvals (id, tool, arguments, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (approval_id, tool, json.dumps(arguments), "pending", time.time()),
        )
        self._conn.commit()
        return approval_id

    def set_approval(self, approval_id: str, status: str) -> None:
        self._conn.execute("UPDATE approvals SET status = ? WHERE id = ?", (status, approval_id))
        self._conn.commit()

    def get_approval(self, approval_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT * FROM approvals WHERE id = ?", (approval_id,)).fetchone()
        return dict(row) if row else None

    def list_approvals(self, status: str | None = "pending") -> list[dict[str, Any]]:
        if status:
            rows = self._conn.execute(
                "SELECT * FROM approvals WHERE status = ? ORDER BY created_at DESC", (status,)
            ).fetchall()
        else:
            rows = self._conn.execute("SELECT * FROM approvals ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]

    def enqueue_message(self, channel: str, recipient: str, body: str) -> dict[str, Any]:
        item_id = str(uuid.uuid4())
        self._conn.execute(
            "INSERT INTO outbox (id, channel, recipient, body, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (item_id, channel, recipient, body, "queued", time.time()),
        )
        self._conn.commit()
        return {"id": item_id, "channel": channel, "recipient": recipient, "status": "queued"}

    def record_routine_run(self, routine_id: str, status: str, output: str) -> None:
        self._conn.execute(
            "INSERT INTO routine_runs (id, routine_id, status, output, created_at) VALUES (?, ?, ?, ?, ?)",
            (str(uuid.uuid4()), routine_id, status, output, time.time()),
        )
        self._conn.commit()


def _pack(vector: list[float]) -> bytes:
    return struct.pack(f"{len(vector)}f", *vector)


def _unpack(blob: bytes) -> list[float]:
    count = len(blob) // 4
    return list(struct.unpack(f"{count}f", blob))
