"""Workflow, rule engine, and FastAPI route tests for Pramaan-AI backend."""

from pathlib import Path

import pytest
from fastapi import HTTPException

import json
from app.main import create_app
from app.models import (
    ActionRequest,
    CreateSessionRequest,
    DossierResponse,
    Modality,
    ObservationCandidate,
    SessionResponse,
)
from app.routes.sessions import (
    apply_action,
    create_session,
    download_artifact,
    get_dossier,
    get_session,
    upload_artifact,
)
from app.storage.db import Database
from app.storage.media import MediaStore
from app.workflow.rules import evaluate_item
from app.workflow.service import WorkflowService
from app.workflow.taskpack import TaskPackNotFoundError, load_task_pack

REPO_ROOT = Path(__file__).resolve().parents[4]
TASKPACKS_DIR = REPO_ROOT / "taskpacks"
CONTRACTS_DIR = REPO_ROOT / "contracts"


@pytest.fixture()
def service(tmp_path: Path) -> WorkflowService:
    db = Database(tmp_path / "test.db")
    media = MediaStore(tmp_path / "media")
    return WorkflowService(
        db=db,
        media=media,
        taskpacks_dir=TASKPACKS_DIR,
        extraction_mode="mock",
    )


class _SyncUploadFile:
    """Minimal UploadFile stand-in so coroutine route handlers run without a socketpair."""

    def __init__(self, filename: str, data: bytes, content_type: str) -> None:
        self.filename = filename
        self.content_type = content_type
        self._data = data

    async def read(self) -> bytes:
        return self._data


def _upload(
    svc: WorkflowService,
    session_id: str,
    item_id: str,
    kind: Modality,
    filename: str,
    data: bytes,
    content_type: str,
    client_request_id: str | None = None,
) -> SessionResponse:
    coro = upload_artifact(
        session_id=session_id,
        svc=svc,
        item_id=item_id,
        kind=kind,
        client_request_id=client_request_id,
        file=_SyncUploadFile(filename, data, content_type),  # type: ignore[arg-type]
    )
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    raise AssertionError("upload_artifact suspended unexpectedly")


def _create_session(svc: WorkflowService) -> str:
    session = create_session(
        CreateSessionRequest(pack_id="demo-equipment-check", pack_version="1.0.0"),
        svc,
    )
    assert session.handoff_status == "in_progress"
    assert session.calculation_summary.open_items_count == 3
    return session.session_id


def _item(session: SessionResponse, item_id: str):
    return next(i for i in session.items if i.item_id == item_id)


def test_happy_path_and_handoff(service: WorkflowService) -> None:
    sid = _create_session(service)

    s = _upload(service, sid, "asset_identity", "photo", "asset_pump.jpg", b"fake-jpg", "image/jpeg")
    assert _item(s, "asset_identity").status == "pending"

    s = _upload(service, sid, "asset_identity", "pdf", "jobsheet.pdf", b"%PDF-1.4", "application/pdf")
    assert _item(s, "asset_identity").status == "consistent"

    _upload(service, sid, "gauge_reading", "audio", "voice_6.5bar.webm", b"fake-audio", "audio/webm")
    s = _upload(service, sid, "gauge_reading", "photo", "gauge_94psi.jpg", b"fake-jpg", "image/jpeg")
    assert _item(s, "gauge_reading").status == "consistent"

    s = _upload(service, sid, "visual_observation", "audio", "visual.webm", b"fake-audio", "audio/webm")
    assert _item(s, "visual_observation").status == "consistent"
    assert s.calculation_summary.open_items_count == 0
    assert s.handoff_status == "ready_for_review"

    submitted = apply_action(sid, ActionRequest(action="submit_for_review"), service)
    assert submitted.handoff_status == "submitted_for_review"

    dossier = get_dossier(sid, service)
    assert dossier.summary.consistent == 3
    assert dossier.summary.conflict == 0
    assert len(dossier.artifacts) == 5

    # Verify artifact download bytes match upload
    first_art = dossier.artifacts[0]
    dl = download_artifact(sid, first_art.id, service)
    assert Path(dl.path).read_bytes() == b"fake-jpg"
    assert dl.media_type == "image/jpeg"


def test_blurry_photo_retake_and_numeric_conflict_survives_refresh(
    service: WorkflowService,
) -> None:
    sid = _create_session(service)

    # 1. Noisy speech -> needs_review until confirmed; provenance preserved
    s = _upload(service, sid, "gauge_reading", "audio", "noisy_4bar.webm", b"fake-audio", "audio/webm")
    assert _item(s, "gauge_reading").status == "needs_review"
    audio_obs_id = s.observations[0].id

    s = apply_action(
        sid,
        ActionRequest(action="confirm", item_id="gauge_reading", candidate_id=audio_obs_id),
        service,
    )
    assert _item(s, "gauge_reading").status == "pending"
    confirmed_obs = next(o for o in s.observations if o.id == audio_obs_id)
    assert confirmed_obs.is_confirmed is True
    assert confirmed_obs.extraction_status == "needs_confirmation"

    # 2. Blurry photo -> retry, earlier photo retained
    s = _upload(service, sid, "gauge_reading", "photo", "gauge_blur.jpg", b"blurry-bytes", "image/jpeg")
    assert _item(s, "gauge_reading").status == "retry"

    # 3. Clear retake -> 6.5 bar vs spoken 4 bar -> conflict
    s = _upload(service, sid, "gauge_reading", "photo", "gauge_6.5bar.jpg", b"sharp-bytes", "image/jpeg")
    gauge = _item(s, "gauge_reading")
    assert gauge.status == "conflict"
    assert len(gauge.candidate_ids) == 3

    # Submit with open issues
    submitted = apply_action(sid, ActionRequest(action="submit_for_review"), service)
    assert submitted.handoff_status == "submitted_with_open_issues"

    # Refresh state & dossier
    refreshed = get_session(sid, service)
    assert _item(refreshed, "gauge_reading").status == "conflict"
    dossier = get_dossier(sid, service)
    assert dossier.handoff_status == "submitted_with_open_issues"
    assert dossier.summary.conflict == 1
    assert dossier.summary.missing_or_pending == 2
    assert len(dossier.artifacts) == 3

    # Cross-session artifact download must 404
    other_sid = _create_session(service)
    with pytest.raises(HTTPException) as exc_info:
        download_artifact(other_sid, dossier.artifacts[0].id, service)
    assert exc_info.value.status_code == 404


def test_wrong_asset_and_outside_authority_escalation(service: WorkflowService) -> None:
    sid = _create_session(service)

    _upload(service, sid, "asset_identity", "photo", "wrong_asset.jpg", b"jpg", "image/jpeg")
    s = _upload(service, sid, "asset_identity", "pdf", "jobsheet.pdf", b"pdf", "application/pdf")
    assert _item(s, "asset_identity").status == "conflict"

    s = _upload(service, sid, "visual_observation", "audio", "safe_to_operate.webm", b"audio", "audio/webm")
    vis = _item(s, "visual_observation")
    assert vis.status == "escalated"
    assert vis.escalation_reason is not None


def test_worker_correction_idempotency_and_manual_note_rules(
    service: WorkflowService,
) -> None:
    sid = _create_session(service)

    # Duplicate client_request_id does not duplicate artifacts or observations
    for _ in range(2):
        s = _upload(
            service,
            sid,
            "gauge_reading",
            "audio",
            "voice_4bar.webm",
            b"audio",
            "audio/webm",
            client_request_id="req-123",
        )
    assert len(s.artifacts) == 1
    assert len(s.observations) == 1

    # Reusing client_request_id for a different item/modality fails with 422
    with pytest.raises(HTTPException) as exc_info:
        _upload(
            service,
            sid,
            "asset_identity",
            "photo",
            "asset.jpg",
            b"jpg",
            "image/jpeg",
            client_request_id="req-123",
        )
    assert exc_info.value.status_code == 422

    # Whitespace client_request_id is normalized to None and never collides
    _upload(
        service,
        sid,
        "gauge_reading",
        "photo",
        "gauge_6.5bar.jpg",
        b"jpg",
        "image/jpeg",
        client_request_id="   ",
    )
    s = _upload(
        service,
        sid,
        "visual_observation",
        "audio",
        "visual.webm",
        b"audio2",
        "audio/webm",
        client_request_id="  ",
    )
    assert len(s.artifacts) == 3

    # Untargeted manual note allowed on visual_observation, rejected on asset_identity & gauge_reading
    for forbidden_item in ("asset_identity", "gauge_reading"):
        with pytest.raises(HTTPException) as exc_info:
            apply_action(
                sid,
                ActionRequest(action="correct", item_id=forbidden_item, value="override"),
                service,
            )
        assert exc_info.value.status_code == 422

    audio_obs_id = next(
        o.id for o in s.observations if o.item_id == "gauge_reading" and o.modality == "audio"
    )
    s = apply_action(
        sid,
        ActionRequest(
            action="correct",
            item_id="gauge_reading",
            candidate_id=audio_obs_id,
            value=6.5,
            unit="bar",
            reason="Worker re-checked gauge and confirmed 6.5 bar.",
        ),
        service,
    )
    gauge = _item(s, "gauge_reading")
    assert gauge.status == "consistent"
    assert len(gauge.candidate_ids) == 3  # original 4 bar + 6.5 bar photo + correction


def test_unsupported_unit_and_mime_validation(service: WorkflowService) -> None:
    sid = _create_session(service)

    # Browser MediaRecorder MIME with codec suffix is accepted
    _upload(
        service,
        sid,
        "gauge_reading",
        "audio",
        "bad_unit_kelvin.webm",
        b"audio",
        "audio/webm;codecs=opus",
    )
    s = _upload(service, sid, "gauge_reading", "photo", "gauge_6.5bar.jpg", b"jpg", "image/jpeg")
    gauge = _item(s, "gauge_reading")
    assert gauge.status == "needs_review"
    assert gauge.rule_result is None

    # Unsupported MIME type rejected with 422
    with pytest.raises(HTTPException) as exc_info:
        _upload(service, sid, "asset_identity", "photo", "bad.txt", b"hi", "text/plain")
    assert exc_info.value.status_code == 422

    # Binary upload with modality 'note' rejected with 422
    with pytest.raises(HTTPException) as exc_info:
        _upload(service, sid, "visual_observation", "note", "note.txt", b"hi", "text/plain")
    assert exc_info.value.status_code == 422


def test_unreadable_and_cross_item_confirm_rejected(service: WorkflowService) -> None:
    sid = _create_session(service)
    s = _upload(service, sid, "gauge_reading", "photo", "gauge_blur.jpg", b"blur", "image/jpeg")
    blur_obs_id = s.observations[0].id

    # Cannot confirm an unreadable candidate
    with pytest.raises(HTTPException) as exc_info:
        apply_action(
            sid,
            ActionRequest(action="confirm", item_id="gauge_reading", candidate_id=blur_obs_id),
            service,
        )
    assert exc_info.value.status_code == 422

    # Cannot confirm a candidate belonging to a different item
    s = _upload(service, sid, "gauge_reading", "audio", "noisy_4bar.webm", b"audio", "audio/webm")
    noisy_id = next(o.id for o in s.observations if o.modality == "audio")
    with pytest.raises(HTTPException) as exc_info:
        apply_action(
            sid,
            ActionRequest(action="confirm", item_id="asset_identity", candidate_id=noisy_id),
            service,
        )
    assert exc_info.value.status_code == 422


def test_shared_fixtures_and_openapi_contract(service: WorkflowService) -> None:
    SessionResponse.model_validate(
        json.loads((CONTRACTS_DIR / "fixtures" / "session.json").read_text(encoding="utf-8"))
    )
    obs = [
        ObservationCandidate.model_validate(o)
        for o in json.loads(
            (CONTRACTS_DIR / "fixtures" / "observations.json").read_text(encoding="utf-8")
        )
    ]
    assert len(obs) == 2

    dossier = DossierResponse.model_validate(
        json.loads((CONTRACTS_DIR / "fixtures" / "dossier.json").read_text(encoding="utf-8"))
    )
    obs_ids = {o.id for o in dossier.observations}
    for item in dossier.item_results:
        for cid in item.candidate_ids:
            assert cid in obs_ids

    exported = json.loads((CONTRACTS_DIR / "openapi.json").read_text(encoding="utf-8"))
    live = create_app(service=service).openapi()
    assert set(exported["paths"].keys()) == set(live["paths"].keys())


def test_taskpack_and_rule_edge_cases() -> None:
    with pytest.raises(TaskPackNotFoundError):
        load_task_pack(TASKPACKS_DIR, "../escape", "1.0.0")

    pack = load_task_pack(TASKPACKS_DIR, "demo-equipment-check", "1.0.0")
    items = {i["item_id"]: i for i in pack["items"]}
    auth = pack["authority_boundary"]

    # None/empty asset IDs must not falsely pass as consistent
    obs_empty = [
        ObservationCandidate(
            id="o1", session_id="s", item_id="asset_identity", source_id="a",
            modality="photo", value=None, extraction_status="readable", created_at="t1",
        ),
        ObservationCandidate(
            id="o2", session_id="s", item_id="asset_identity", source_id="b",
            modality="pdf", value="   ", extraction_status="readable", created_at="t2",
        ),
    ]
    assert evaluate_item(items["asset_identity"], obs_empty, auth).status == "needs_review"
