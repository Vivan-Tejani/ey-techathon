"""HTTP endpoints for sessions, artifacts, actions, and review dossiers."""

from typing import Annotated
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.models import (
    ActionRequest,
    CreateSessionRequest,
    DossierResponse,
    Modality,
    SessionResponse,
)
from app.workflow.service import SessionNotFoundError, ValidationError, WorkflowService
from app.workflow.taskpack import TaskPackNotFoundError

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


def get_workflow_service() -> WorkflowService:
    """Dependency overridden by app.main with configured singleton."""
    raise NotImplementedError("WorkflowService dependency not configured.")


ServiceDep = Annotated[WorkflowService, Depends(get_workflow_service)]


@router.post("", response_model=SessionResponse, status_code=201)
def create_session(req: CreateSessionRequest, svc: ServiceDep) -> SessionResponse:
    try:
        return svc.create_session(req.pack_id, req.pack_version)
    except TaskPackNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, svc: ServiceDep) -> SessionResponse:
    try:
        return svc.get_session(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/{session_id}/artifacts", response_model=SessionResponse)
async def upload_artifact(
    session_id: str,
    svc: ServiceDep,
    item_id: Annotated[str, Form()],
    kind: Annotated[Modality, Form()],
    client_request_id: Annotated[str | None, Form()] = None,
    file: UploadFile = File(...),
) -> SessionResponse:
    content = await file.read()
    try:
        return svc.register_artifact(
            session_id=session_id,
            item_id=item_id,
            modality=kind,
            filename=file.filename or "upload.bin",
            content_type=file.content_type or "application/octet-stream",
            content=content,
            client_request_id=client_request_id,
        )
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{session_id}/actions", response_model=SessionResponse)
def apply_action(
    session_id: str, req: ActionRequest, svc: ServiceDep
) -> SessionResponse:
    try:
        return svc.apply_action(session_id, req)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/{session_id}/dossier", response_model=DossierResponse)
def get_dossier(session_id: str, svc: ServiceDep) -> DossierResponse:
    try:
        return svc.get_dossier(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{session_id}/artifacts/{artifact_id}")
def download_artifact(session_id: str, artifact_id: str, svc: ServiceDep) -> FileResponse:
    try:
        artifact, path = svc.get_artifact_file(session_id, artifact_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact file missing on disk.")
    return FileResponse(
        path=path,
        media_type=artifact.content_type,
        filename=artifact.filename,
    )
