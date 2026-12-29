# Changelog

This file records repository changes. Proposed features stay in the [Build Log](Build%20Log.md) and [technical structure](structure.md) until implemented and verified.

## Unreleased

### Added

- Sample task pack (`taskpacks/demo-equipment-check.json`) covering `asset_identity`, `gauge_reading` (`bar`/`psi` conversion and tolerance), `visual_observation`, allowed MIME types, `open_required_items_count`, and authority-boundary escalation keywords.
- Shared contract fixtures in `contracts/fixtures/` (`session.json`, `observations.json`, `dossier.json`) validated against the API Pydantic models, plus exported OpenAPI schema at `contracts/openapi.json`.
- FastAPI backend scaffold in `apps/api/` (`pyproject.toml`, `.env.example`, `app/config.py`, `app/models.py`, `app/main.py`, `app/routes/sessions.py`) exposing `/health` and session, artifact upload/download, action, and dossier endpoints.
- SQLite persistence (`apps/api/app/storage/db.py`) with foreign keys, WAL mode, `(session_id, client_request_id)` upload idempotency, revision-preserving observations, and audit events, plus traversal-guarded session-scoped media storage (`apps/api/app/storage/media.py`).
- Versioned task pack loader (`apps/api/app/workflow/taskpack.py`), deterministic mock extraction boundary (`apps/api/app/extraction/mock_extractor.py`), deterministic rule engine (`apps/api/app/workflow/rules.py`), and workflow service (`apps/api/app/workflow/service.py`).
- Backend workflow and route test suite (`apps/api/tests/workflow/test_workflow_api.py`) covering happy path, noisy speech confirmation, blurry photo retake, numeric conflict, refresh persistence, wrong asset, safety-verdict escalation, corrections, idempotency, MIME/unit checks, and contract validation.
- `structure.md` documents the selected React, FastAPI, SQLite and AI extraction stack with links to the relevant provider documentation.
- Defined the target repo tree, four branch and directory ownership boundaries, and independent first milestones for the worker app, extraction, backend and reviewer app.
- Specified the proposed shared records, HTTP endpoints, task-pack conventions, mock fixtures, media handling, local configuration and evidence audit trail.
- Documented the merge order, end-to-end checks, stress cases and working screenshots and results to collect for the PPT.
- `changelog.md` establishes a record of documentation and implementation changes.

### Implementation status

- **Implemented and verified (mock mode):** `taskpacks/demo-equipment-check.json`, `contracts/fixtures/`, `contracts/openapi.json`, and the `apps/api` backend (SQLite + local media storage, deterministic rule engine, workflow service, FastAPI routes, and 8 passing tests in `apps/api/tests/workflow/test_workflow_api.py`).
- **Still planned:** React worker and reviewer frontend (`apps/web/`), live Sarvam/Gemini/OpenCV extraction adapters (`EXTRACTION_MODE=live`), and Playwright end-to-end tests (`tests/e2e/`).

## Earlier repository history

- `4663014` added the four-person [Build Log](Build%20Log.md), including feature priorities, workstream assignments, fixture ideas, evaluation and the intended PPT story.
