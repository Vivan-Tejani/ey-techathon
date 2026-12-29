"""FastAPI entry point for Pramaan-AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routes.sessions import get_workflow_service, router as sessions_router
from app.storage.db import Database
from app.storage.media import MediaStore
from app.workflow.service import WorkflowService


def create_app(service: WorkflowService | None = None) -> FastAPI:
    app = FastAPI(
        title="Pramaan-AI Workflow API",
        version="0.1.0",
        description="Session state, deterministic evidence checks, audit events, and review dossiers.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if service is None:
        db = Database(settings.database_path)
        media = MediaStore(settings.media_dir)
        service = WorkflowService(
            db=db,
            media=media,
            taskpacks_dir=settings.taskpacks_dir,
            extraction_mode=settings.extraction_mode,
        )

    app.dependency_overrides[get_workflow_service] = lambda: service
    app.include_router(sessions_router)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "extraction_mode": service.extraction_mode}

    return app


app = create_app()
