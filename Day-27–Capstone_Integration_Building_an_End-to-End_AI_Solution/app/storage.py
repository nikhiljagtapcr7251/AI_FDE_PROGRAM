from __future__ import annotations

import json
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.schemas import (
    AuditLogRecord,
    ChatMessageRecord,
    DecisionRecord,
    SessionDetail,
    SessionSummary,
    SolutionDraft,
)


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


class CapstoneStore:
    """Thread-safe SQLite store for sessions, messages, proposals, and audit logs."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    turn_count INTEGER NOT NULL DEFAULT 0,
                    accumulated_json TEXT NOT NULL DEFAULT '{}'
                );

                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS proposals (
                    proposal_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    proposal_json TEXT NOT NULL,
                    decision_json TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (session_id) REFERENCES sessions (session_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    trace_id TEXT NOT NULL,
                    session_id TEXT,
                    action TEXT NOT NULL,
                    status TEXT NOT NULL,
                    details_json TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );
                """
            )

    # ------------------------------------------------------------------
    # Sessions & Messages
    # ------------------------------------------------------------------

    def create_session(
        self, title: str = "New CXone Implementation", session_id: str | None = None
    ) -> SessionSummary:
        sid = session_id or f"sess-{uuid4().hex[:12]}"
        now = _utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, title, created_at, updated_at, turn_count, accumulated_json)
                VALUES (?, ?, ?, ?, 0, '{}')
                """,
                (sid, title.strip()[:120] or "New CXone Implementation", now, now),
            )
        return SessionSummary(
            session_id=sid,
            title=title.strip()[:120] or "New CXone Implementation",
            created_at=_parse_dt(now),
            updated_at=_parse_dt(now),
            turn_count=0,
            latest_status=None,
        )

    def ensure_session(
        self,
        session_id: str | None,
        default_title: str = "CXone Implementation Session",
    ) -> SessionSummary:
        if session_id:
            existing = self.get_session_summary(session_id)
            if existing is not None:
                return existing
            return self.create_session(title=default_title, session_id=session_id)
        return self.create_session(title=default_title)

    def get_session_summary(self, session_id: str) -> SessionSummary | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT s.session_id, s.title, s.created_at, s.updated_at, s.turn_count,
                       (SELECT p.status FROM proposals p
                        WHERE p.session_id = s.session_id
                        ORDER BY p.created_at DESC LIMIT 1) AS latest_status
                FROM sessions s
                WHERE s.session_id = ?
                """,
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return SessionSummary(
            session_id=row["session_id"],
            title=row["title"],
            created_at=_parse_dt(row["created_at"]),
            updated_at=_parse_dt(row["updated_at"]),
            turn_count=row["turn_count"],
            latest_status=row["latest_status"],
        )

    def list_sessions(self, limit: int = 50) -> list[SessionSummary]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT s.session_id, s.title, s.created_at, s.updated_at, s.turn_count,
                       (SELECT p.status FROM proposals p
                        WHERE p.session_id = s.session_id
                        ORDER BY p.created_at DESC LIMIT 1) AS latest_status
                FROM sessions s
                ORDER BY s.updated_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            SessionSummary(
                session_id=r["session_id"],
                title=r["title"],
                created_at=_parse_dt(r["created_at"]),
                updated_at=_parse_dt(r["updated_at"]),
                turn_count=r["turn_count"],
                latest_status=r["latest_status"],
            )
            for r in rows
        ]

    def get_session_detail(self, session_id: str) -> SessionDetail | None:
        with self._lock, self._connect() as conn:
            s_row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if s_row is None:
                return None

            m_rows = conn.execute(
                """
                SELECT id, session_id, role, content, metadata_json, created_at
                FROM messages
                WHERE session_id = ?
                ORDER BY id ASC
                """,
                (session_id,),
            ).fetchall()

            p_rows = conn.execute(
                """
                SELECT proposal_id FROM proposals
                WHERE session_id = ?
                ORDER BY created_at DESC
                """,
                (session_id,),
            ).fetchall()

        messages = [
            ChatMessageRecord(
                id=m["id"],
                session_id=m["session_id"],
                role=m["role"],
                content=m["content"],
                metadata=json.loads(m["metadata_json"] or "{}"),
                created_at=_parse_dt(m["created_at"]),
            )
            for m in m_rows
        ]
        return SessionDetail(
            session_id=s_row["session_id"],
            title=s_row["title"],
            created_at=_parse_dt(s_row["created_at"]),
            updated_at=_parse_dt(s_row["updated_at"]),
            turn_count=s_row["turn_count"],
            accumulated_requirements=json.loads(s_row["accumulated_json"] or "{}"),
            messages=messages,
            proposal_ids=[p["proposal_id"] for p in p_rows],
        )

    def delete_session(self, session_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM sessions WHERE session_id = ?", (session_id,)
            )
        return cur.rowcount > 0

    def append_message(
        self,
        session_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        *,
        increment_turn: bool = False,
    ) -> ChatMessageRecord:
        now = _utc_now_iso()
        meta_json = json.dumps(metadata or {})
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO messages (session_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (session_id, role, content, meta_json, now),
            )
            msg_id = int(cur.lastrowid)
            if increment_turn:
                conn.execute(
                    """
                    UPDATE sessions
                    SET turn_count = turn_count + 1, updated_at = ?
                    WHERE session_id = ?
                    """,
                    (now, session_id),
                )
            else:
                conn.execute(
                    "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                    (now, session_id),
                )
        return ChatMessageRecord(
            id=msg_id,
            session_id=session_id,
            role=role,  # type: ignore[arg-type]
            content=content,
            metadata=metadata or {},
            created_at=_parse_dt(now),
        )

    def update_session_context(
        self,
        session_id: str,
        accumulated_requirements: dict[str, Any],
        *,
        title: str | None = None,
    ) -> None:
        now = _utc_now_iso()
        acc_json = json.dumps(accumulated_requirements)
        with self._lock, self._connect() as conn:
            if title:
                conn.execute(
                    """
                    UPDATE sessions
                    SET accumulated_json = ?, title = ?, updated_at = ?
                    WHERE session_id = ?
                    """,
                    (acc_json, title.strip()[:120], now, session_id),
                )
            else:
                conn.execute(
                    """
                    UPDATE sessions
                    SET accumulated_json = ?, updated_at = ?
                    WHERE session_id = ?
                    """,
                    (acc_json, now, session_id),
                )

    # ------------------------------------------------------------------
    # Proposals & Human Decisions
    # ------------------------------------------------------------------

    def save_proposal(self, proposal: SolutionDraft) -> SolutionDraft:
        payload = proposal.model_dump_json()
        decision_json = (
            proposal.decision.model_dump_json() if proposal.decision else None
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO proposals
                (proposal_id, session_id, status, proposal_json, decision_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(proposal.proposal_id),
                    proposal.session_id,
                    proposal.status,
                    payload,
                    decision_json,
                    proposal.created_at.isoformat(),
                    proposal.updated_at.isoformat(),
                ),
            )
            conn.execute(
                "UPDATE sessions SET updated_at = ? WHERE session_id = ?",
                (proposal.updated_at.isoformat(), proposal.session_id),
            )
        return proposal

    def get_proposal(self, proposal_id: str) -> SolutionDraft | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT proposal_json FROM proposals WHERE proposal_id = ?",
                (proposal_id,),
            ).fetchone()
        if row is None:
            return None
        return SolutionDraft.model_validate_json(row["proposal_json"])

    def list_proposals(
        self, session_id: str | None = None, limit: int = 50
    ) -> list[SolutionDraft]:
        with self._lock, self._connect() as conn:
            if session_id:
                rows = conn.execute(
                    """
                    SELECT proposal_json FROM proposals
                    WHERE session_id = ?
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (session_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT proposal_json FROM proposals
                    ORDER BY created_at DESC LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [SolutionDraft.model_validate_json(r["proposal_json"]) for r in rows]

    def update_proposal_decision(
        self, proposal: SolutionDraft, decision: DecisionRecord
    ) -> SolutionDraft:
        now = datetime.now(UTC)
        updated = proposal.model_copy(
            update={
                "status": decision.decision,
                "decision": decision,
                "updated_at": now,
            }
        )
        return self.save_proposal(updated)

    # ------------------------------------------------------------------
    # Audit Logs & Counts
    # ------------------------------------------------------------------

    def record_audit(
        self,
        *,
        trace_id: str,
        session_id: str | None,
        action: str,
        status: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_logs (trace_id, session_id, action, status, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    session_id,
                    action,
                    status,
                    json.dumps(details or {}),
                    _utc_now_iso(),
                ),
            )

    def list_audit_logs(self, limit: int = 50) -> list[AuditLogRecord]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, trace_id, session_id, action, status, details_json, created_at
                FROM audit_logs
                ORDER BY id DESC LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            AuditLogRecord(
                id=r["id"],
                trace_id=r["trace_id"],
                session_id=r["session_id"],
                action=r["action"],
                status=r["status"],
                details=json.loads(r["details_json"] or "{}"),
                created_at=_parse_dt(r["created_at"]),
            )
            for r in rows
        ]

    def counts(self) -> dict[str, int]:
        with self._lock, self._connect() as conn:
            sessions_count = int(
                conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            )
            proposals_count = int(
                conn.execute("SELECT COUNT(*) FROM proposals").fetchone()[0]
            )
        return {"sessions": sessions_count, "proposals": proposals_count}
