# CampusLens: The Visual Q&A Assistant

Internship project, **Track 1: Visual Intelligence (Image + Text)**.

CampusLens has three required modules:

| # | Module | Planned approach |
|---|--------|------------------|
| 1 | **Visual Q&A** | Vision-language model + campus knowledge base (RAG) |
| 2 | **Instant Campus Digest** | OCR + multimodal summarisation |
| 3 | **Campus Dot-Connector** | Multi-image reasoning via multi-turn Gemini prompting |

**Stack:** React + Vite · Python + FastAPI · SQLite (PostgreSQL-ready) · Google Gemini API · ChromaDB · Pillow/OpenCV · PyMuPDF

## Current status (Phase 2: Gemini integration)

Implemented:

- FastAPI backend: health check, CORS, env config, centralised JSON errors, image-upload validation, SQLite database layer.
- Image submissions for all three modules are validated, stored, recorded in the database and listed in a history view (with delete).
- React dashboard with sidebar navigation, three module pages, reusable image uploader, loading / error / success states.
- **Gemini integration (backend only):** a reusable `GeminiService` using the official `google-genai` SDK. It supports text-only, single-image, multi-image and structured-JSON requests, with timeouts, one retry for transient errors, image validation/resizing, and safe error messages. A developer test page (**Gemini Test** in the sidebar) and two test endpoints exercise it.

Not implemented yet: OCR/digest logic, RAG / ChromaDB, PDF ingestion, the multi-turn comparison workflow, users/login. The three module pages still only save submissions (status `awaiting_ai`); they do not call Gemini yet.

**Verification status:** the Gemini service is covered by offline tests (request shapes, image preparation, error mapping, endpoint validation). Calls to the real Gemini API need your API key, so run the live tests yourself (see "Testing the integration").

## Project layout

```
campuslens/
├── backend/
│   ├── app/
│   │   ├── core/        config.py (env settings), errors.py (central error handling)
│   │   ├── db/          base.py, session.py (engine, sessions, init_db)
│   │   ├── models/      user, document, upload, history (SQLAlchemy)
│   │   ├── schemas/     Pydantic request/response models
│   │   ├── routers/     health, stats, submissions, history, uploads, gemini
│   │   ├── services/    image_service (Pillow), upload_service, gemini_service (Gemini SDK)
│   │   └── main.py      app factory, CORS, router registration
│   ├── tests/           pytest suite
│   ├── data/            SQLite DB + uploaded images (git-ignored)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/ (api, components, hooks, pages, styles)
│   ├── package.json
│   └── .env.example
├── .gitignore
└── README.md
```

## Prerequisites

- **Python 3.11+** (developed on 3.12) and **Node.js 18+** (developed on 22) with npm.
- Git (optional, for version control).

## Setup and run

Open **two terminals** from the `campuslens` folder.

### 1. Backend (terminal 1)

macOS / Linux:
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

Windows (PowerShell):
```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8000
```
If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process Bypass` first, or use `.venv\Scripts\activate.bat` in Command Prompt.

Check it: open <http://127.0.0.1:8000/api/health> (JSON) or <http://127.0.0.1:8000/docs> (interactive API docs).

### 2. Frontend (terminal 2)

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. In development, Vite proxies `/api` to the backend, so no extra frontend config is needed.

### 3. Tests

```bash
cd backend
pytest
```
Tests use a temporary database and upload folder; they never touch your real data.

## Configuration

`backend/.env` (copied from `.env.example`):

| Variable | Purpose | Default |
|----------|---------|---------|
| `DATABASE_URL` | SQLAlchemy URL. SQLite now; PostgreSQL later | `sqlite:///./data/campuslens.db` |
| `UPLOAD_DIR` | Where images are stored | `./data/uploads` |
| `MAX_UPLOAD_MB` | Per-image size limit | `10` |
| `MAX_FILES_PER_REQUEST` | Images per submission | `8` |
| `CORS_ORIGINS` | Allowed frontend origins (comma-separated) | `http://localhost:5173,http://127.0.0.1:5173` |
| `GEMINI_API_KEY` | Your Gemini key. Server-side only | empty |
| `GEMINI_MODEL` | Model code (see "Choosing a model") | `gemini-3.8-flash` |
| `GEMINI_API_MODE` | `interactions` (Google's recommended API) or `generate_content` (older, still supported) | `interactions` |
| `GEMINI_TIMEOUT_SECONDS` | Per-request timeout | `60` |
| `GEMINI_MAX_OUTPUT_TOKENS` | Output limit (thinking tokens count too) | `8192` |
| `GEMINI_THINKING_LEVEL` | `low`, `medium`, `high`, or empty for the model default | `low` |
| `GEMINI_MAX_RETRIES` | Extra attempts after rate-limit / 5xx / timeout errors | `1` |

The API key is read only by the backend (never sent to the browser or written to logs). The health endpoint reports only whether a key is set (true/false), never the key itself.

## API (current)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Server, database, limits, key-configured flag |
| GET | `/api/stats` | Counts of submissions, images, documents, users |
| POST | `/api/submissions` | multipart: `module`, `files[]`, optional `note`, `labels` (JSON list), `options` (JSON object) |
| GET | `/api/history?module=&limit=&offset=` | List submissions |
| GET / DELETE | `/api/history/{id}` | Read / delete a submission and its files |
| GET | `/api/uploads/{id}/file` | Stored image |
| GET | `/api/gemini/status` | Gemini settings (model, mode, key set or not). No network call, never returns the key |
| POST | `/api/gemini/test` | multipart: `question`, optional `files[]` (0 = text only, 1 = single image, 2+ = multi-image), optional `structured=true`. Calls the real Gemini API |

Module rules enforced by the server: `visual_qa` needs exactly 1 image and a question; `digest` needs exactly 1 image; `dot_connector` needs at least 2 images.

All errors share one shape: `{"error": {"code": "...", "message": "...", "details": ...}}`.

## Upload validation

The server checks the real file content with Pillow (not the file name or the browser-supplied type): only JPEG, PNG and WebP are accepted; the size limit, file count, minimum dimensions and a pixel-count limit (decompression-bomb guard) are enforced; files are renamed to random UUIDs. The browser also pre-checks type, size and count for faster feedback.

## Database

SQLite file at `backend/data/campuslens.db`, created automatically on first start.

- `users`: reserved for a later auth phase
- `documents`: reserved for knowledge-base PDFs (RAG phase)
- `uploads`: stored images and verified metadata (size, dimensions, SHA-256, label)
- `processing_history`: one row per submission (module, status, note, options, result, error)

Tables are created with `create_all` for now. Only portable column types are used; add Alembic migrations before switching to PostgreSQL.

## Gemini integration

### 1. Get a Gemini API key

1. Open **Google AI Studio**: <https://aistudio.google.com/apikey> and sign in with a Google account.
2. Create an API key (new users usually get a project and key automatically; otherwise choose "Create API key").
3. Copy the key. Treat it like a password: do not share it, post it, or commit it to Git.

Notes from Google's documentation:
- New accounts start on the **free tier**, which has lower rate limits. On the free tier, Google states that prompts and responses **may be used to improve Google products**; on the paid tier they are not. Do not send private photos (for example, images of people or student records) with a free-tier key. Use campus-safe sample images for testing.
- Since 28 May 2026, new keys created in AI Studio are "auth keys" by default. Use the key exactly as AI Studio shows it.
- Which models the free tier includes can change. If you get a quota or access error, check your plan in AI Studio.

### 2. Configure it

```bash
cd backend
cp .env.example .env        # Windows: copy .env.example .env
```
Open `backend/.env` and set:
```
GEMINI_API_KEY=paste-your-key-here
```
Save, then **restart the backend** (settings are read at startup). `.env` is git-ignored. Never put the key in the frontend, in `frontend/.env`, or in a screenshot.

### 3. Choosing a model

The default is `gemini-3.8-flash`. It was checked on 2026-12-07 against Google's official model page: it is a stable model that accepts image input and supports structured outputs. Google retires and renames models often (for example, the Gemini 2.5 models were retired on 1 December 2026), so before relying on it, check <https://ai.google.dev/gemini-api/docs/models> and the deprecations page. To change the model, edit `GEMINI_MODEL` in `.env` and restart. No code change is needed. Notes: `minimal` thinking is rejected by this model, and sampling settings such as `temperature` are ignored on newer models, so the service does not send them.

### 4. Testing the integration

**In the UI:** start both servers, open <http://localhost:5173/gemini-test>. The Connection card should say "Set on server". Then:
1. *Text only:* type a question, leave images empty, click **Send to Gemini**.
2. *Single image:* add one photo and ask "What text is visible in this image?".
3. *Multiple images:* add 2 or more photos and ask "What differs between these images?".
4. Tick **Structured JSON output** to get a schema-constrained JSON answer.

**With curl:**
```bash
curl -X POST http://127.0.0.1:8000/api/gemini/test -F question="Say hello in one sentence."
curl -X POST http://127.0.0.1:8000/api/gemini/test -F question="What is in this image?" -F files=@photo.jpg
curl -X POST http://127.0.0.1:8000/api/gemini/test -F question="Compare these" -F files=@a.jpg -F files=@b.jpg
curl -X POST http://127.0.0.1:8000/api/gemini/test -F question="Describe it" -F structured=true -F files=@photo.jpg
```

**Automated live tests** (real API calls; skipped if no key is set):
```bash
cd backend
pytest tests/test_gemini_live.py -v -s
```
They check a text answer, reading text from one generated image, telling two images apart, and structured JSON. Run `pytest` alone for the offline tests, which never contact Google.

### 5. How it works and what it protects

- `services/gemini_service.py` is the only place that talks to Gemini. Later modules call `generate_text`, `generate_with_images` or `generate_json`.
- Images are validated, rotated per EXIF, **re-encoded (which strips EXIF/GPS metadata)** and downsized to at most 2048 px before being sent.
- Interactions API requests use `store=false`, so Google does not keep the interaction for later retrieval.
- Logs contain only counts, sizes, timings and token usage, never the key, prompts or images. Upstream error text is redacted before being shown.
- Test images sent to `/api/gemini/test` are processed in memory only; they are not saved to disk or the database.
- Google calls the older `generateContent` API "legacy but fully supported" and recommends the Interactions API for new projects. If the Interactions path misbehaves for you, set `GEMINI_API_MODE=generate_content` and restart.

### Gemini error codes

| Code (HTTP) | Meaning | Fix |
|---|---|---|
| `gemini_not_configured` (503) | No key set | Add `GEMINI_API_KEY` to `backend/.env`, restart |
| `gemini_auth_error` (502) | Key rejected / no access | Re-copy the key; check the key's project and that the Gemini API is enabled |
| `gemini_model_not_found` (502) | Unknown or retired model | Fix `GEMINI_MODEL` |
| `gemini_rate_limited` (429) | Quota / rate limit | Wait and retry; check plan in AI Studio |
| `gemini_timeout` (504) | No answer in time | Retry, send fewer/smaller images, raise `GEMINI_TIMEOUT_SECONDS` |
| `gemini_network_error` (503) | Server cannot reach Google | Check internet, firewall, proxy |
| `gemini_unavailable` (503) | Google-side outage (5xx) | Retry later |
| `gemini_bad_request` (502) | Request rejected (details in message) | Read the message; check the model name and settings |
| `gemini_blocked` (422) | Safety filter blocked it | Use a different image or question |
| `gemini_truncated` (502) | Answer hit the output limit | Raise `GEMINI_MAX_OUTPUT_TOKENS` |
| `invalid_image`, `unsupported_image_type` (422/415) | Bad upload | Use JPEG, PNG or WebP |

## Troubleshooting

- **"Cannot reach the CampusLens server"** in the UI: the backend is not running, or is not on port 8000. Start it, or set `VITE_PROXY_TARGET` in `frontend/.env`.
- **Port already in use:** change the port (`--port 8001`) and set `VITE_PROXY_TARGET=http://127.0.0.1:8001`.
- **CORS error when calling the API from another origin:** add that origin to `CORS_ORIGINS` in `backend/.env` and restart.
- **`pip install` fails on Windows:** make sure you use Python 3.11+ and an activated virtual environment.

## Next phases

1. Knowledge base: PDF upload, PyMuPDF extraction, chunking, ChromaDB embeddings.
2. Module 1: grounded Visual Q&A with sources.
3. Module 2: OCR and structured summaries.
4. Module 3: multi-turn comparison workflow.
