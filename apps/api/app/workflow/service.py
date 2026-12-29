"""Workflow service coordinating storage, extraction, rules, and dossier assembly."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from app.extraction.mock_extractor import extract
from app.models import (
    ActionRequest,
    ArtifactRecord,
    AuditEvent,
    DossierResponse,
    DossierSummary,
    HandoffStatus,
    ItemResult,
    Modality,
    ObservationCandidate,
    SessionResponse,
)
from app.storage.db import Database
from app.storage.media import MediaStore
from app.workflow.rules import evaluate_calculation_summary, evaluate_item
from app.workflow.taskpack import load_task_pack


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}"


def _base_mime(content_type: str) -> str:
    return content_type.split(";", 1)[0].strip().lower()


class SessionNotFoundError(KeyError):
    """Raised when a session ID does not exist."""


class ValidationError(ValueError):
    """Raised for invalid item IDs, actions, or unsupported file types."""


class WorkflowService:
    """Orchestrates session lifecycle, artifact extraction, rules, and dossiers."""

    def __init__(
        self,
        db: Database,
        media: MediaStore,
        taskpacks_dir: Path,
        extraction_mode: str = "mock",
    ) -> None:
        self.db = db
        self.media = media
        self.taskpacks_dir = taskpacks_dir
        self.extraction_mode = extraction_mode

    def create_session(self, pack_id: str, pack_version: str) -> SessionResponse:
        pack = load_task_pack(self.taskpacks_dir, pack_id, pack_version)
        session_id = _new_id("sess")
        now = _utc_now()
        self.db.create_session(session_id, pack_id, pack_version, "in_progress", now)

        for item_def in pack["items"]:
            result = evaluate_item(
                item_def, [], pack.get("authority_boundary", {})
            )
            self.db.upsert_item_result(session_id, result)

        self.db.add_audit_event(
            AuditEvent(
                event_id=_new_id("evt"),
                session_id=session_id,
                event_type="session_created",
                item_id=None,
                actor="system",
                detail=f"Session started with {pack_id}@{pack_version}",
                timestamp=now,
            )
        )
        return self.get_session(session_id)

    def get_session(self, session_id: str) -> SessionResponse:
        row = self.db.get_session_row(session_id)
        if not row:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")
        pack = load_task_pack(
            self.taskpacks_dir, row["pack_id"], row["pack_version"]
        )
        items = self._ordered_item_results(session_id, pack)
        calc = evaluate_calculation_summary(pack, items)
        return SessionResponse(
            session_id=row["session_id"],
            pack_id=row["pack_id"],
            pack_version=row["pack_version"],
            is_illustrative=bool(pack.get("is_illustrative", True)),
            handoff_status=row["handoff_status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            items=items,
            artifacts=self.db.list_artifacts(session_id),
            observations=self.db.list_observations(session_id),
            calculation_summary=calc,
        )

    def register_artifact(
        self,
        session_id: str,
        item_id: str,
        modality: Modality,
        filename: str,
        content_type: str,
        content: bytes,
        client_request_id: str | None = None,
    ) -> SessionResponse:
        row = self.db.get_session_row(session_id)
        if not row:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")

        normalized_req_id = (
            client_request_id.strip() or None
            if client_request_id is not None
            else None
        )
        if normalized_req_id:
            existing = self.db.find_artifact_by_client_request(
                session_id, normalized_req_id
            )
            if existing:
                if existing.item_id != item_id or existing.modality != modality:
                    raise ValidationError(
                        f"client_request_id '{normalized_req_id}' already used for "
                        f"({existing.item_id}, {existing.modality})."
                    )
                return self.get_session(session_id)

        if modality == "note":
            raise ValidationError(
                "Manual notes cannot be uploaded as binary artifacts; use POST /actions with action='correct'."
            )

        pack = load_task_pack(
            self.taskpacks_dir, row["pack_id"], row["pack_version"]
        )
        item_def = self._find_item_def(pack, item_id)

        base_type = _base_mime(content_type) if content_type else "application/octet-stream"
        allowed_mimes = pack.get("allowed_mime_types", {}).get(modality)
        if allowed_mimes and base_type not in allowed_mimes:
            if base_type != "application/octet-stream":
                raise ValidationError(
                    f"Unsupported content type '{content_type}' for {modality}. "
                    f"Allowed: {', '.join(allowed_mimes)}"
                )

        if self.extraction_mode != "mock":
            raise ValidationError(
                f"Extraction mode '{self.extraction_mode}' is not wired yet; set EXTRACTION_MODE=mock."
            )

        now = _utc_now()
        artifact_id = _new_id(modality)
        relpath = self.media.save_bytes(session_id, artifact_id, filename, content)
        ext = extract(item_def, modality, filename, content)

        artifact = ArtifactRecord(
            id=artifact_id,
            session_id=session_id,
            item_id=item_id,
            modality=modality,
            filename=filename,
            content_type=base_type,
            quality_status=ext.quality_status,
            quality_reason=ext.quality_reason,
            url=f"/api/sessions/{session_id}/artifacts/{artifact_id}",
            captured_at=now,
            client_request_id=normalized_req_id,
        )
        self.db.save_artifact(artifact, relpath)

        obs = ObservationCandidate(
            id=_new_id("obs"),
            session_id=session_id,
            item_id=item_id,
            source_id=artifact_id,
            modality=modality,
            value=ext.value,
            unit=ext.unit,
            raw_excerpt=ext.raw_excerpt,
            extraction_status=ext.extraction_status,
            failure_reason=ext.failure_reason,
            source_locator=ext.source_locator,
            is_worker_correction=False,
            is_confirmed=False,
            created_at=now,
        )
        self.db.save_observation(obs)

        self.db.add_audit_event(
            AuditEvent(
                event_id=_new_id("evt"),
                session_id=session_id,
                event_type="artifact_uploaded",
                item_id=item_id,
                actor="worker",
                detail=f"Uploaded {modality} '{filename}' ({ext.extraction_status}).",
                metadata={
                    "artifact_id": artifact_id,
                    "observation_id": obs.id,
                    "extraction_mode": self.extraction_mode,
                },
                timestamp=now,
            )
        )

        self._reevaluate_item(session_id, pack, item_def)
        self.db.update_session_status(
            session_id,
            self._derive_handoff_status(row["handoff_status"], session_id, pack),
            now,
        )
        return self.get_session(session_id)

    def apply_action(self, session_id: str, req: ActionRequest) -> SessionResponse:
        row = self.db.get_session_row(session_id)
        if not row:
            raise SessionNotFoundError(f"Session '{session_id}' not found.")
        pack = load_task_pack(
            self.taskpacks_dir, row["pack_id"], row["pack_version"]
        )
        now = _utc_now()

        if req.action == "submit_for_review":
            items = self._ordered_item_results(session_id, pack)
            calc = evaluate_calculation_summary(pack, items)
            new_status: HandoffStatus = (
                "submitted_for_review"
                if calc.open_items_count == 0
                else "submitted_with_open_issues"
            )
            self.db.update_session_status(session_id, new_status, now)
            self.db.add_audit_event(
                AuditEvent(
                    event_id=_new_id("evt"),
                    session_id=session_id,
                    event_type="handoff_submitted",
                    item_id=None,
                    actor=req.actor,
                    detail=f"Submitted for review ({new_status}; {calc.open_items_count} open item(s)).",
                    metadata={"reason": req.reason} if req.reason else None,
                    timestamp=now,
                )
            )
            return self.get_session(session_id)

        if not req.item_id:
            raise ValidationError(f"item_id is required for action '{req.action}'.")
        item_def = self._find_item_def(pack, req.item_id)
        safe_actions = item_def.get("safe_actions", ["confirm", "correct", "escalate"])
        if req.action not in safe_actions:
            raise ValidationError(
                f"Action '{req.action}' is not allowed for item '{req.item_id}'."
            )

        if req.action == "confirm":
            if not req.candidate_id:
                raise ValidationError("candidate_id is required for 'confirm'.")
            updated = self.db.confirm_observation(
                session_id, req.item_id, req.candidate_id, req.actor
            )
            if not updated:
                raise ValidationError(
                    f"Candidate '{req.candidate_id}' not found for item '{req.item_id}' or is unreadable."
                )
            self.db.add_audit_event(
                AuditEvent(
                    event_id=_new_id("evt"),
                    session_id=session_id,
                    event_type="observation_confirmed",
                    item_id=req.item_id,
                    actor=req.actor,
                    detail=f"Confirmed candidate '{req.candidate_id}'.",
                    timestamp=now,
                )
            )
            self._reevaluate_item(session_id, pack, item_def)

        elif req.action == "correct":
            if req.value is None:
                raise ValidationError("value is required for 'correct'.")
            obs_list = [
                o for o in self.db.list_observations(session_id) if o.item_id == req.item_id
            ]
            target_modality: Modality = "note"
            if req.candidate_id:
                match = next((o for o in obs_list if o.id == req.candidate_id), None)
                if not match:
                    raise ValidationError(
                        f"Candidate '{req.candidate_id}' not found for item '{req.item_id}'."
                    )
                target_modality = match.modality
            else:
                can_note = bool(item_def.get("allow_manual_note")) and (
                    "note" in item_def.get("required_any_of_modalities", [])
                    or "note" in item_def.get("optional_modalities", [])
                )
                if not can_note:
                    raise ValidationError(
                        f"candidate_id is required to correct a reading on '{req.item_id}'."
                    )

            correction = ObservationCandidate(
                id=_new_id("obs"),
                session_id=session_id,
                item_id=req.item_id,
                source_id=f"worker-correction-{req.actor}",
                modality=target_modality,
                value=req.value,
                unit=req.unit,
                raw_excerpt=req.reason or f"Worker entered: {req.value} {req.unit or ''}".strip(),
                extraction_status="readable",
                is_worker_correction=True,
                is_confirmed=True,
                confirmed_by=req.actor,
                created_at=now,
            )
            self.db.save_observation(correction)
            self.db.add_audit_event(
                AuditEvent(
                    event_id=_new_id("evt"),
                    session_id=session_id,
                    event_type="observation_corrected",
                    item_id=req.item_id,
                    actor=req.actor,
                    detail=f"Worker corrected {target_modality} to '{req.value} {req.unit or ''}'.".strip(),
                    metadata={"new_candidate_id": correction.id, "replaces": req.candidate_id},
                    timestamp=now,
                )
            )
            self._reevaluate_item(session_id, pack, item_def)

        elif req.action == "escalate":
            reason = req.reason or "Worker requested qualified reviewer decision."
            self.db.add_audit_event(
                AuditEvent(
                    event_id=_new_id("evt"),
                    session_id=session_id,
                    event_type="item_escalated",
                    item_id=req.item_id,
                    actor=req.actor,
                    detail=reason,
                    timestamp=now,
                )
            )
            self._reevaluate_item(
                session_id, pack, item_def, explicit_escalation_reason=reason
            )

        self.db.update_session_status(
            session_id,
            self._derive_handoff_status(row["handoff_status"], session_id, pack),
            now,
        )
        return self.get_session(session_id)

    def get_dossier(self, session_id: str) -> DossierResponse:
        session = self.get_session(session_id)
        counts = {
            "consistent": 0,
            "conflict": 0,
            "pending": 0,
            "retry": 0,
            "needs_review": 0,
            "escalated": 0,
        }
        for item in session.items:
            counts[item.status] += 1

        return DossierResponse(
            session_id=session.session_id,
            pack_id=session.pack_id,
            pack_version=session.pack_version,
            is_illustrative=session.is_illustrative,
            handoff_status=session.handoff_status,
            created_at=session.created_at,
            updated_at=session.updated_at,
            summary=DossierSummary(
                total_items=len(session.items),
                consistent=counts["consistent"],
                conflict=counts["conflict"],
                missing_or_pending=counts["pending"],
                retry=counts["retry"],
                needs_review=counts["needs_review"],
                escalated=counts["escalated"],
            ),
            calculation_summary=session.calculation_summary,
            item_results=session.items,
            artifacts=session.artifacts,
            observations=session.observations,
            audit_history=self.db.list_audit_events(session_id),
        )

    def get_artifact_file(
        self, session_id: str, artifact_id: str
    ) -> tuple[ArtifactRecord, Path]:
        row = self.db.get_artifact_with_path(session_id, artifact_id)
        if not row:
            raise SessionNotFoundError(
                f"Artifact '{artifact_id}' not found in session '{session_id}'."
            )
        artifact, relpath = row
        return artifact, self.media.resolve_path(relpath)

    def _find_item_def(self, pack: dict[str, Any], item_id: str) -> dict[str, Any]:
        for item in pack["items"]:
            if item["item_id"] == item_id:
                return item
        raise ValidationError(f"Unknown checklist item '{item_id}'.")

    def _ordered_item_results(
        self, session_id: str, pack: dict[str, Any]
    ) -> list[ItemResult]:
        by_id = {r.item_id: r for r in self.db.list_item_results(session_id)}
        return [by_id[item["item_id"]] for item in pack["items"] if item["item_id"] in by_id]

    def _reevaluate_item(
        self,
        session_id: str,
        pack: dict[str, Any],
        item_def: dict[str, Any],
        explicit_escalation_reason: str | None = None,
    ) -> ItemResult:
        existing = next(
            (r for r in self.db.list_item_results(session_id) if r.item_id == item_def["item_id"]),
            None,
        )
        esc_reason = explicit_escalation_reason or (
            existing.escalation_reason if existing and existing.status == "escalated" else None
        )
        item_obs = [
            o
            for o in self.db.list_observations(session_id)
            if o.item_id == item_def["item_id"]
        ]
        result = evaluate_item(
            item_def,
            item_obs,
            pack.get("authority_boundary", {}),
            explicit_escalation_reason=esc_reason,
        )
        self.db.upsert_item_result(session_id, result)
        return result

    def _derive_handoff_status(
        self, current: HandoffStatus, session_id: str, pack: dict[str, Any]
    ) -> HandoffStatus:
        if current in ("submitted_for_review", "submitted_with_open_issues"):
            return current
        items = self._ordered_item_results(session_id, pack)
        calc = evaluate_calculation_summary(pack, items)
        return "ready_for_review" if calc.open_items_count == 0 else "in_progress"
