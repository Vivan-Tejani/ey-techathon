# Pramaan-AI technical structure

This document is the implementation plan for EY Techathon 7.0 PS2. The [Build Log](Build%20Log.md) covers the product, workstreams and planned demo. This document defines the repository layout, exact stack and boundaries four teammates can build against independently. See the [changelog](changelog.md) for changes to the repository.

**Status:** Proposed architecture. Paths, endpoints and commands below describe the target scaffold. The sample equipment check uses illustrative data. Swap in the prescribed EY task pack once the team has it.

## 1. Architecture

Keep one GitHub repo, one React app and one FastAPI process. The worker and reviewer have different routes in the same frontend. AI extraction is an importable Python module, with a standalone runner for benchmarks. It shares the backend environment and can be developed against fixture files.

```mermaid
flowchart LR
    W["Worker app"] -->|"Audio, photo, PDF"| A["FastAPI"]
    A --> E["Extraction module"]
    E --> S["Sarvam speech to text"]
    E --> G["Gemini field extraction"]
    E --> Q["OpenCV image quality"]
    E -->|"Source-linked candidates"| A
    P["Versioned JSON task pack"] --> V["Workflow and rules"]
    A --> V
    V --> D["SQLite and local evidence files"]
    R["Reviewer app"] -->|"Dossier and evidence requests"| A
```

The AI produces candidate observations. Workflow code decides whether evidence is missing, comparable, consistent or conflicting. Preserve each source separately. A worker correction creates a revision and a review handoff preserves remaining issues. Safety and other professional verdicts go to a qualified reviewer.

## 2. Exact MVP stack

| Layer | Choice | Purpose and setup |
|---|---|---|
| Web | React, TypeScript, Vite, React Router and CSS Modules | One frontend with worker and reviewer routes. Standardize on Node.js 22.12+ in the Node 22 line and commit the npm lockfile. Use native fetch with a shared API client. |
| Capture | Browser MediaRecorder, file inputs and native media previews | Push-to-talk capped at 20 seconds. Accept photo capture or upload and PDF upload. Keep audio file upload available for rehearsals. |
| Audio normalization | FFmpeg installed on the backend host | Decode supported browser recordings into mono WAV for speech processing. Keep the original artifact for review. Test the output of the actual demo browser before the rehearsal. |
| Speech | Sarvam Saaras `saaras:v4` with REST and `mode=codemix`, via the `sarvamai` Python SDK | First choice for Hinglish short clips. Keep the raw transcript and retain the original audio. Add timestamps when available. |
| Field extraction | Gemini `gemini-4-hydrogen` through `google-genai`, plus Pydantic output validation | Extract candidate values from photos, PDFs and speech transcripts. Model ID is configurable. Smoke-test model access and structured output using a real demo fixture before depending on it. |
| Image quality | `opencv-python-headless` | Start with blur screening calibrated against demo photos. Return a retake reason when quality is poor. A separate asset-ID check can catch a sharp photo of the wrong subject. |
| API | Python 3.12, FastAPI, Uvicorn, Pydantic v2, `python-multipart` | Sessions, uploads, typed responses, rules and dossiers. Use `uv` and commit `uv.lock` when dependencies are installed. |
| State and media | SQLite with Python `sqlite3`, local media directory, versioned JSON task packs | Store sessions, artifact metadata, observations, item decisions and audit events. Store original files outside the web app's public directory and serve them by artifact ID. |
| Verification and export | pytest, Playwright, browser print CSS | Test extraction and rules in Python, exercise the full app with Playwright, and print the reviewer dossier to PDF. |

Reference docs: [Vite setup](https://vite.dev/guide/) · [Sarvam speech to text](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/overview) · [Gemini Hydrogen](https://aistudio.google.com/docs/models/gemini-4-hydrogen) · [FastAPI file uploads](https://fastapi.tiangolo.com/tutorial/request-files/).

## 3. Target repository tree

```text
ey-techathon/
├── Build Log.md                          # Product and workstream plan
├── structure.md                           # This architecture and integration plan
├── changelog.md                           # Repository changes and implementation status
├── README.md                              # First-run and demo instructions
├── .gitignore                             # Secrets, runtime data, caches and test output
├── contracts/
│   ├── openapi.json                       # P3 · API contract exported from FastAPI
│   └── fixtures/
│       ├── session.json                   # P1 · mock worker session
│       ├── observations.json              # P2/P3 · extraction candidates
│       └── dossier.json                   # P4 · reviewer dossier for the same session
├── taskpacks/
│   └── demo-equipment-check.json          # P3 · illustrative checklist and rules
├── apps/
│   ├── web/
│   │   ├── package.json
│   │   ├── package-lock.json
│   │   ├── vite.config.ts                 # API proxy during local development
│   │   └── src/
│   │       ├── worker/                    # P1 · checklist, record, upload, correct
│   │       ├── reviewer/                  # P4 · dossier, source previews, print
│   │       └── shared/                    # Router, API client and generated types
│   └── api/
│       ├── .env.example                   # Server config names and placeholders
│       ├── pyproject.toml
│       ├── uv.lock
│       ├── app/
│       │   ├── main.py                    # P3 · FastAPI entry point
│       │   ├── routes/                    # P3 · session, artifacts, actions, dossier
│       │   ├── workflow/                  # P3 · task pack, state, validation
│       │   ├── storage/                   # P3 · SQLite, media, event history
│       │   └── extraction/                # P2 · speech, vision, quality, fixture CLI
│       └── tests/
│           ├── extraction/               # P2 · parsing and quality fixtures
│           └── workflow/                 # P3 · state, rules, dossier
├── fixtures/
│   └── demo/                              # Shared illustrative data and labels
├── tests/
│   └── e2e/                               # P4 · Playwright happy path and stress tests
└── docs/
    └── demo/                              # P4 · runbook and measured results
```

The four features should stay in their owned directories. Coordinate edits to shared config, routing and types through whoever is coordinating the merge. Commit small test fixtures the team can share. Keep API keys, local databases and captured development sessions out of Git.

## 4. Four parallel workstreams

| Person | Branch and main paths | First independent milestone | Handoff |
|---|---|---|---|
| **1 · Worker app** | `feat/worker-app` · `apps/web/src/worker/` | Use `session.json` and fake upload responses to build checklist progress, audio recording, photo and PDF upload, processing, readback and correction. | Worker route `/worker/:sessionId`, supported capture formats, and screenshots of retake and conflict states. |
| **2 · AI extraction** | `feat/evidence-extraction` · `apps/api/app/extraction/` | Run live extraction on labeled audio, photos and a mock PDF without starting the web app. Build mock extraction for CI. | An `extract(artifact, item_definition)` boundary returning typed candidates and quality reasons; benchmark results with representative failures. |
| **3 · Backend** | `feat/workflow-api` · API routes, workflow, storage, task packs and OpenAPI | Drive a session through upload, conflict and handoff with fake candidates. Persist media by ID and keep past revisions. | App server, versioned demo pack, typed API, fixtures and rule tests. Generate the OpenAPI snapshot when the API changes. |
| **4 · Reviewer and QA** | `feat/reviewer-dossier` · `apps/web/src/reviewer/`, `tests/e2e/`, `docs/demo/` | Render a fake review dossier with exceptions first and both sources visible. Write expected results for the happy path, noisy speech, blurry image and open conflict. | Reviewer route `/review/:sessionId`, printable report, Playwright tests, test results and PPT evidence. |

### Day-one shared decisions

1. Commit the sample pack, agreed records and three mock responses together. Use the same session ID, item IDs and evidence IDs across fixtures.
2. Start with one asset, one gauge reading and one visual observation. Both readings in the conflict fixture refer to the same asset and observation moment.
3. Agree on the recorder MIME types, accepted extensions, validation limits and supported browser before making media integration part of the critical path.
4. Generate frontend TypeScript types from the OpenAPI contract using `openapi-typescript`. Review breaking changes together and update the affected fixtures in the same pull request.
5. Settle the date and names for the first merge. Keep additions such as spoken replies, a supervisor queue, vector matching and offline capture behind the integrated demo milestone.

## 5. Data and API contract

| Record | Required contents |
|---|---|
| **Task pack** | Pack ID and version, item IDs, prompts, required modalities, value type, supported units and configured rule IDs. Pin the pack version to each session. |
| **Artifact** | ID, session ID, item ID, modality, server-managed file reference, capture or upload timestamp and quality state. Store optional locators such as a PDF page or audio interval when available. |
| **Observation** | ID, item ID, source artifact ID, extracted value and unit or a null value, raw excerpt when available, extraction state and optional source locator. |
| **Item result** | Item ID, workflow state, reason, candidate IDs and next action. Keep a rule outcome when a rule ran and an escalation reason when a person must review it. |
| **Dossier** | Session ID, pack version, handoff state, item results, counts derived from those results, evidence links and relevant audit history. |

Keep extraction states such as `readable`, `unreadable` and `needs_confirmation` separate from workflow states such as `pending`, `retry`, `consistent`, `conflict`, `needs_review` and `escalated`. Use an action to capture who confirmed or corrected a value. A handoff can carry open items.

| Endpoint | Proposed behavior |
|---|---|
| `POST /api/sessions` | Start a session using a pack ID and version; return the session and checklist. |
| `GET /api/sessions/{id}` | Return current items, evidence state and next actions. Refresh after a correction or interrupted request. |
| `POST /api/sessions/{id}/artifacts` | Accept multipart `item_id`, `kind`, `client_request_id` and `file`. Save once, process, then return the updated state. |
| `POST /api/sessions/{id}/actions` | Apply `confirm`, `correct`, `escalate` or `submit_for_review` to the session or the relevant item. Include the candidate ID when confirming or correcting. |
| `GET /api/sessions/{id}/dossier` | Return the persisted reviewer view with open issues and evidence links. |
| `GET /api/sessions/{id}/artifacts/{artifactId}` | Serve the artifact after checking that it belongs to the requested session. Provide the content type needed by the viewer. |

For the first build, keep the media request synchronous and show the processing state in the browser. A readable request with unusable evidence returns the workflow's retry state. A malformed request, unsupported format or unavailable provider gets an explicit error and recovery path. Use client request IDs so repeating a request after a timeout does not duplicate observations. Keep the original artifact and create a new record for a worker correction or retake.

### Validation and audit rules

- Normalize fields only according to the active pack. Compare values only when asset, observation context and units are compatible.
- Keep the speech and photo candidates even when they disagree. A successful comparison shows consistency, and a mismatch shows both sources with a targeted follow-up.
- A blurred or unreadable source cannot satisfy a required evidence check. A worker-entered replacement retains its own provenance and confirmation status.
- Record state transitions, correction and handoff events, rule outcomes, provider model and latency where available. Sensitive media stays in the evidence store.
- Provide an expert-review action on the worker screen. When the request is outside the system's authority, capture the question and relevant evidence for the reviewer.

## 6. Local run and configuration

These are the commands the scaffold should support once the team implements it. Document platform-specific prerequisites in the future README.

| Area | Planned command or value |
|---|---|
| Install backend | In `apps/api`, run `uv sync`. Ensure Python 3.12 and FFmpeg are available. |
| Run API | From `apps/api`, run `uv run uvicorn app.main:app --reload --port 8000`. |
| Install and run web | In `apps/web`, run `npm ci` and `npm run dev`. Vite proxies relative `/api` calls to port 8000. |
| Tests | Backend package supports `uv run pytest`. Root Playwright setup should expose a documented command for mock-mode end-to-end tests. |
| Keys and models | Local API env uses `SARVAM_API_KEY`, `GEMINI_API_KEY`, `SARVAM_STT_MODEL=saaras:v4` and `GEMINI_EXTRACTION_MODEL=gemini-4-hydrogen`. Set server working paths for the SQLite file, evidence directory and task packs. |
| Fixture mode | Set an extraction mode such as `EXTRACTION_MODE=mock` for local rehearsals and deterministic tests. Switch to `live` for measured runs. Make the mode visible in screenshots or logs when reporting results. |

For a one-laptop demo, use localhost. A separate phone accessing the app over the network needs an HTTPS origin for browser microphone permissions. Test the phone, camera orientation and file-upload fallback before rehearsing. Use synthetic or consented team media for the prototype.

## 7. Merge, verify and collect PPT evidence

| Gate | What has to work |
|---|---|
| **Scaffold** | All four teammates can pull the repo and load the same synthetic session fixtures. Their workstreams can run with no live provider keys. |
| **Mock integration** | Create a session from the worker page and open the same session in the reviewer page. A fake two-source conflict survives a refresh and appears with its original evidence. |
| **Live extraction** | Switch on voice first, then photo, then PDF. Confirm that both models' results map to the agreed schema. Save test outcomes and watch for incorrect numbers, units and negation. |
| **Workflow stress tests** | Use noisy Hinglish plus a blurry image, then a clear retake with a conflicting reading. Test a missing field, a declined permission or provider failure, and a request for a professional verdict. Verify that an unresolved handoff remains unresolved in the dossier. |
| **Deck evidence** | Capture screenshots from the same integrated session. Keep the source-linked conflict and reviewer view, measured results with sample counts, and an honest example of a failure or limitation. Prepare a labeled fallback recording for a bad connection. |

Suggested first test fixtures: matching voice and photo, noisy Hinglish with a number and unit, blurred label, spoken 4 bar versus photographed 6.5 bar, wrong asset ID, missing mandatory input, duplicate submission retry and a request for a safety verdict. Keep some examples held out until rehearsal. Record the build identifier, mode, expected outcome and actual outcome for each run.

The first release target is a repeatable end-to-end demo on the laptop. Consider an offline capture queue, a separate supervisor dashboard, spoken prompts or vector search once the live path works and testing shows where those additions would help.
