"""SQLite persistence for sessions, artifacts, observations, item results, and audit events."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.models import (
    ArtifactRecord,
    AuditEvent,
    HandoffStatus,
    ItemResult,
    ObservationCandidate,
    RuleResult,
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    pack_id TEXT NOT NULL,
    pack_version TEXT NOT NULL,
    handoff_status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS artifacts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    modality TEXT NOT NULL,
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    storage_relpath TEXT NOT NULL,
    quality_status TEXT NOT NULL,
    quality_reason TEXT,
    captured_at TEXT NOT NULL,
    client_request_id TEXT,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_artifacts_idempotency
ON artifacts (session_id, client_request_id)
WHERE client_request_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS observations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    modality TEXT NOT NULL,
    value_json TEXT,
    unit TEXT,
    raw_excerpt TEXT,
    extraction_status TEXT NOT NULL,
    failure_reason TEXT,
    source_locator_json TEXT,
    is_worker_correction INTEGER NOT NULL DEFAULT 0,
    is_confirmed INTEGER NOT NULL DEFAULT 0,
    confirmed_by TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS item_results (
    session_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    candidate_ids_json TEXT NOT NULL,
    next_action TEXT NOT NULL,
    rule_result_json TEXT,
    escalation_reason TEXT,
    PRIMARY KEY (session_id, item_id),
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_events (
    event_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    item_id TEXT,
    actor TEXT NOT NULL,
    detail TEXT NOT NULL,
    metadata_json TEXT,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);
"""


class Database:
    """Thin SQLite wrapper for Pramaan-AI session state."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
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
        with self.connect() as conn:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA_SQL)

    def create_session(
        self,
        session_id: str,
        pack_id: str,
        pack_version: str,
        handoff_status: HandoffStatus,
        created_at: str,
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (session_id, pack_id, pack_version, handoff_status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (session_id, pack_id, pack_version, handoff_status, created_at, created_at),
            )

    def get_session_row(self, session_id: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE session_id = ?", (session_id,)
            ).fetchone()
            return dict(row) if row else None

    def update_session_status(
        self, session_id: str, handoff_status: HandoffStatus, updated_at: str
    ) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE sessions SET handoff_status = ?, updated_at = ? WHERE session_id = ?",
                (handoff_status, updated_at, session_id),
            )

    def find_artifact_by_client_request(
        self, session_id: str, client_request_id: str
    ) -> ArtifactRecord | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM artifacts WHERE session_id = ? AND client_request_id = ?",
                (session_id, client_request_id),
            ).fetchone()
            return self._row_to_artifact(row) if row else None

    def save_artifact(self, artifact: ArtifactRecord, storage_relpath: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO artifacts (
                    id, session_id, item_id, modality, filename, content_type,
                    storage_relpath, quality_status, quality_reason, captured_at, client_request_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    artifact.id,
                    artifact.session_id,
                    artifact.item_id,
                    artifact.modality,
                    artifact.filename,
                    artifact.content_type,
                    storage_relpath,
                    artifact.quality_status,
                    artifact.quality_reason,
                    artifact.captured_at,
                    artifact.client_request_id,
                ),
            )

    def get_artifact_with_path(
        self, session_id: str, artifact_id: str
    ) -> tuple[ArtifactRecord, str] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM artifacts WHERE session_id = ? AND id = ?",
                (session_id, artifact_id),
            ).fetchone()
            if not row:
                return None
            return self._row_to_artifact(row), row["storage_relpath"]

    def list_artifacts(self, session_id: str) -> list[ArtifactRecord]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM artifacts WHERE session_id = ? ORDER BY captured_at ASC, rowid ASC",
                (session_id,),
            ).fetchall()
            return [self._row_to_artifact(r) for r in rows]

    def save_observation(self, obs: ObservationCandidate) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO observations (
                    id, session_id, item_id, source_id, modality, value_json, unit,
                    raw_excerpt, extraction_status, failure_reason, source_locator_json,
                    is_worker_correction, is_confirmed, confirmed_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    obs.id,
                    obs.session_id,
                    obs.item_id,
                    obs.source_id,
                    obs.modality,
                    json.dumps(obs.value),
                    obs.unit,
                    obs.raw_excerpt,
                    obs.extraction_status,
                    obs.failure_reason,
                    json.dumps(obs.source_locator) if obs.source_locator else None,
                    1 if obs.is_worker_correction else 0,
                    1 if obs.is_confirmed else 0,
                    obs.confirmed_by,
                    obs.created_at,
                ),
            )

    def confirm_observation(
        self, session_id: str, item_id: str, candidate_id: str, confirmed_by: str
    ) -> bool:
        """Mark a readable/needs_confirmation candidate as confirmed while preserving extraction_status."""
        with self.connect() as conn:
            cur = conn.execute(
                """
                UPDATE observations
                SET is_confirmed = 1, confirmed_by = ?
                WHERE session_id = ? AND item_id = ? AND id = ? AND extraction_status != 'unreadable'
                """,
                (confirmed_by, session_id, item_id, candidate_id),
            )
            return cur.rowcount > 0

    def list_observations(self, session_id: str) -> list[ObservationCandidate]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM observations WHERE session_id = ? ORDER BY created_at ASC, rowid ASC",
                (session_id,),
            ).fetchall()
            return [self._row_to_observation(r) for r in rows]

    def upsert_item_result(self, session_id: str, result: ItemResult) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO item_results (
                    session_id, item_id, title, status, reason,
                    candidate_ids_json, next_action, rule_result_json, escalation_reason
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id, item_id) DO UPDATE SET
                    title = excluded.title,
                    status = excluded.status,
                    reason = excluded.reason,
                    candidate_ids_json = excluded.candidate_ids_json,
                    next_action = excluded.next_action,
                    rule_result_json = excluded.rule_result_json,
                    escalation_reason = excluded.escalation_reason
                """,
                (
                    session_id,
                    result.item_id,
                    result.title,
                    result.status,
                    result.reason,
                    json.dumps(result.candidate_ids),
                    result.next_action,
                    result.rule_result.model_dump_json() if result.rule_result else None,
                    result.escalation_reason,
                ),
            )

    def list_item_results(self, session_id: str) -> list[ItemResult]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM item_results WHERE session_id = ? ORDER BY rowid ASC",
                (session_id,),
            ).fetchall()
            return [self._row_to_item_result(r) for r in rows]

    def add_audit_event(self, event: AuditEvent) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (
                    event_id, session_id, event_type, item_id, actor, detail, metadata_json, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.event_id,
                    event.session_id,
                    event.event_type,
                    event.item_id,
                    event.actor,
                    event.detail,
                    json.dumps(event.metadata) if event.metadata else None,
                    event.timestamp,
                ),
            )

    def list_audit_events(self, session_id: str) -> list[AuditEvent]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM audit_events WHERE session_id = ? ORDER BY timestamp ASC, rowid ASC",
                (session_id,),
            ).fetchall()
            return [
                AuditEvent(
                    event_id=r["event_id"],
                    session_id=r["session_id"],
                    event_type=r["event_type"],
                    item_id=r["item_id"],
                    actor=r["actor"],
                    detail=r["detail"],
                    metadata=json.loads(r["metadata_json"]) if r["metadata_json"] else None,
                    timestamp=r["timestamp"],
                )
                for r in rows
            ]

    @staticmethod
    def _row_to_artifact(row: sqlite3.Row) -> ArtifactRecord:
        return ArtifactRecord(
            id=row["id"],
            session_id=row["session_id"],
            item_id=row["item_id"],
            modality=row["modality"],
            filename=row["filename"],
            content_type=row["content_type"],
            quality_status=row["quality_status"],
            quality_reason=row["quality_reason"],
            url=f"/api/sessions/{row['session_id']}/artifacts/{row['id']}",
            captured_at=row["captured_at"],
            client_request_id=row["client_request_id"],
        )

    @staticmethod
    def _row_to_observation(row: sqlite3.Row) -> ObservationCandidate:
        return ObservationCandidate(
            id=row["id"],
            session_id=row["session_id"],
            item_id=row["item_id"],
            source_id=row["source_id"],
            modality=row["modality"],
            value=json.loads(row["value_json"]) if row["value_json"] is not None else None,
            unit=row["unit"],
            raw_excerpt=row["raw_excerpt"],
            extraction_status=row["extraction_status"],
            failure_reason=row["failure_reason"],
            source_locator=(
                json.loads(row["source_locator_json"])
                if row["source_locator_json"]
                else None
            ),
            is_worker_correction=bool(row["is_worker_correction"]),
            is_confirmed=bool(row["is_confirmed"]),
            confirmed_by=row["confirmed_by"],
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_item_result(row: sqlite3.Row) -> ItemResult:
        return ItemResult(
            item_id=row["item_id"],
            title=row["title"],
            status=row["status"],
            reason=row["reason"],
            candidate_ids=json.loads(row["candidate_ids_json"]),
            next_action=row["next_action"],
            rule_result=(
                RuleResult.model_validate_json(row["rule_result_json"])
                if row["rule_result_json"]
                else None
            ),
            escalation_reason=row["escalation_reason"],
        )
