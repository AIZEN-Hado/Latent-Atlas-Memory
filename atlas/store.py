"""Exact-input recall control. Callers supply trusted, current access policy."""
from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path
import sqlite3
from typing import Callable

Inputs = tuple[tuple[str, str], ...]
Access = Callable[[str, str | None], bool]


class State(str, Enum):
    APPLICABLE = "applicable"
    STALE = "stale"
    CONFLICT = "conflicting"
    UNKNOWN = "unknown"
    DENIED = "denied"


@dataclass(frozen=True)
class Evidence:
    event_id: str
    workspace: str
    topic: str
    scope: str
    inputs: Inputs
    claim: str
    verified: bool = False


@dataclass(frozen=True)
class Query:
    workspace: str
    topic: str
    inputs: Inputs
    max_chars: int = 2_000


@dataclass(frozen=True)
class Recall:
    state: State
    claim: str | None = None
    evidence_id: str | None = None
    truncated: bool = False


def _key(inputs: Inputs) -> str:
    if len({name for name, _ in inputs}) != len(inputs):
        raise ValueError("duplicate input key")
    return json.dumps(sorted(inputs), ensure_ascii=False, separators=(",", ":"))


class Store:
    def __init__(self, path: str | Path, *, can_read: Access):
        self._can_read = can_read
        self._db = sqlite3.connect(path)
        self._db.executescript("""
            CREATE TABLE IF NOT EXISTS episode(
                id TEXT PRIMARY KEY,
                workspace TEXT NOT NULL, topic TEXT NOT NULL, scope TEXT NOT NULL,
                inputs TEXT NOT NULL, claim TEXT NOT NULL, verified INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS episode_lookup
                ON episode(workspace, topic, verified, inputs);
        """)

    def close(self) -> None:
        self._db.close()

    def record(self, event: Evidence) -> None:
        """Trusted ingest only. Model text is data, never a verification signal."""
        if not all((event.event_id, event.workspace, event.topic, event.scope, event.claim)):
            raise ValueError("episode fields must not be empty")
        if event.verified and not event.inputs:
            raise ValueError("verified evidence requires input provenance")
        values = (event.event_id, event.workspace, event.topic, event.scope,
                  _key(event.inputs), event.claim, int(event.verified))
        with self._db:
            self._db.execute("INSERT OR IGNORE INTO episode VALUES (?,?,?,?,?,?,?)", values)
            row = self._db.execute("SELECT * FROM episode WHERE id=?", (event.event_id,)).fetchone()
            if row != values:
                raise ValueError("event ID already refers to different evidence")

    def recall(self, q: Query) -> Recall:
        key = _key(q.inputs)
        if q.max_chars < 0:
            raise ValueError("max_chars must be nonnegative")
        if not self._can_read(q.workspace, None):
            return Recall(State.DENIED)
        visible = self._db.execute("""
            SELECT id,scope,claim FROM episode
            WHERE workspace=? AND topic=? AND verified=1 AND inputs=? ORDER BY id
        """, (q.workspace, q.topic, key))
        first = None
        for event_id, scope, claim in visible:
            if not self._can_read(q.workspace, scope):
                continue
            if first is None:
                first = (event_id, claim)
            elif first[1] != claim:
                return Recall(State.CONFLICT)
        if first is not None:
            event_id, claim = first
            if len(claim) + len(event_id) > q.max_chars:
                return Recall(State.APPLICABLE, truncated=True)
            return Recall(State.APPLICABLE, claim, event_id)
        old = self._db.execute("""
            SELECT DISTINCT scope FROM episode
            WHERE workspace=? AND topic=? AND verified=1 AND inputs<>?
        """, (q.workspace, q.topic, key))
        if any(self._can_read(q.workspace, scope) for (scope,) in old):
            return Recall(State.STALE)
        return Recall(State.UNKNOWN)

    def history(self, evidence_id: str) -> Evidence | None:
        """Do not distinguish absent evidence from inaccessible evidence."""
        row = self._db.execute("SELECT * FROM episode WHERE id=?", (evidence_id,)).fetchone()
        if row is None:
            return None
        event_id, workspace, topic, scope, inputs, claim, verified = row
        if not self._can_read(workspace, None) or not self._can_read(workspace, scope):
            return None
        return Evidence(event_id, workspace, topic, scope,
                        tuple(tuple(x) for x in json.loads(inputs)), claim, bool(verified))
