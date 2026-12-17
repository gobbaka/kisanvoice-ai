# KisanVoice AI — Closed-Loop Crop Advisory System

> **An AI system that helps farmers identify crop problems, obtain verified local agricultural advice, and track whether the recommended treatment actually worked.**

Built for Indian smallholder farmers with multilingual voice/text/photo interaction in **Telugu (`తెలుగు`)**, **Tenglish (`తెలుగు + English`)**, and **Indian English (`en-IN`)**, grounded against local **ICAR / PJTSAU / RBK / KVK** crop safety guides and backed by SQLite outcome tracking.

---

## Core Product Capabilities

1. **Diagnose & Advice (`POST /api/diagnose`)**
   - Voice-first microphone capture with automatic post-speech silence stop (VAD), typed queries, and crop/leaf photo inspection (`JPG`/`PNG`/`WebP`, up to `5 MB`).
   - Uses **SemanticCache & Smart Model Router** (optional low-latency gateway) + **Google Gemini** (`gemini-2.5-flash` -> `gemini-2.0-flash`) when `GEMINI_API_KEY` is configured, and falls back gracefully to a rich offline **Demo Mode** without crashing.
   - Grounds every diagnosis against `data/verified_crop_guides.json` (`Paddy`, `Chilli`, `Cotton`, `Tomato`, `Brinjal`, `Rose`, and General Crop Care) to return **3 clear verified steps**, **Safe Dosage**, **Safety Precautions**, **RBK/KVK verification tags**, and a crisp **2–3 sentence TTS summary**.
   - Auto-generates a persistent tracked Case ID (e.g. `KV-2026-001`) with status `Awaiting Follow-up` and a **5-day check-in reminder date**.

2. **Treatment Tracker & Auto-Escalation (`GET /api/cases`, `POST /api/cases/{case_id}/outcome`)**
   - Lists all tracked cases in SQLite (`kisanvoice.db`) with status badges (`Awaiting Follow-up`, `Worked`, `Needs Escalation`).
   - One-tap farmer check-ins (**Worked ✅**, **Partial ⚠️**, **Not Worked ❌**) plus optional field notes.
   - Any `partial` or `not_worked` outcome automatically generates a safe **second-line recommendation** and flags the case for **local RBK / KVK Agriculture Officer consultation**.

3. **Impact Metrics & Voice Accessibility**
   - Tracks **Total Cases Diagnosed**, **Treatments Verified**, **Recovery Success Rate %**, and **Escalated Cases** live from SQLite.
   - Native Telugu & Indian English audio playback (`gTTS` primary returning `audio/mpeg`, optional secondary `GEMINI_TTS_MODEL`, browser `speechSynthesis` fallback) with persistent `HTMLAudioElement` gesture unlock.

---

## Layered Architecture

```mermaid
flowchart LR
    Farmer["Farmer UI (Agri-Trust 3-Tab Web App)\nVoice / Text / Crop Photo"] --> API["FastAPI API Layer\n/api/diagnose, /api/cases, /api/tts, /api/health"]
    API --> Diag["services/diagnosis_service.py\nRouter + Gemini + Offline Demo Fallback"]
    Diag --> Verifier["services/advisory_verifier.py\nGrounds against data/verified_crop_guides.json"]
    Verifier --> Tracker["services/case_tracker.py\nSQLite (kisanvoice.db) Case ID & 5-Day Follow-up"]
    API --> Speech["backend/app/services/speech.py\ngTTS (lang='te'/'en') -> Gemini TTS -> Browser"]
    Tracker --> Outcomes["POST /api/cases/{id}/outcome\nWorked / Partial / Not Worked -> Second-Line Officer Escalation"]
```

### Project Structure

```text
kisanvoice-ai/
├── main.py                              # Root ASGI entrypoint (`uvicorn main:app --reload`)
├── services/                            # Clean package re-exports (`services.*`)
│   ├── diagnosis_service.py
│   ├── advisory_verifier.py
│   └── case_tracker.py
├── data/
│   └── verified_crop_guides.json        # Structured ICAR / KVK / RBK verified crop protocols
├── backend/
│   ├── app/
│   │   ├── main.py                      # FastAPI routes & static mounting
│   │   ├── config.py                    # Settings & Gemini client factory
│   │   ├── models.py                    # Pydantic request/response contracts
│   │   └── services/
│   │       ├── ai_assistant.py          # Semantic Router + Gemini cascade + Demo engine
│   │       ├── diagnosis_service.py     # Diagnosis orchestrator & crisp TTS summary builder
│   │       ├── advisory_verifier.py     # Local crop guide verifier & escalation engine
│   │       ├── case_tracker.py          # SQLite persistence & Impact Metrics
│   │       ├── speech.py                # STT + gTTS-first native Telugu/English TTS
│   │       ├── references.py            # Trusted ICAR / PJTSAU resource matcher
│   │       └── session_store.py         # Conversation session store
│   └── requirements.txt
├── frontend/                            # Agri-Trust 3-Tab Responsive UI (served at `/static`)
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/
│   ├── test_api.py                      # Legacy chat, voice, photo, router & TTS tests
│   └── test_closed_loop.py              # Closed-loop /api/diagnose, /api/cases & escalation tests
├── Dockerfile
├── docker-compose.yml
└── .env.example
```

---

## API Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | Returns `status`, `mode` (`gemini` / `demo`), `gemini_mode` (`Live` / `Demo`), SQLite `db_status`, `total_tracked_cases`, and `supported_languages` |
| `POST /api/diagnose` | Accepts JSON or multipart (`query`/`text`, optional crop `image`, optional `audio` + `language`), returns structured diagnosis, 3 verified treatment steps, dosage/safety notes, 2–3 sentence `tts_summary`, and saved `CaseRecord` (`KV-YYYY-NNN`) |
| `GET /api/cases` | Lists all tracked farmer cases plus `metrics` (`total_cases_diagnosed`, `treatments_verified`, `recovery_success_rate`, `escalated_cases`) |
| `POST /api/cases/{case_id}/outcome` | Records `worked` / `partial` / `not_worked` + `farmer_notes`, auto-generating second-line Agriculture Officer escalation advice when needed |
| `POST /api/tts` | Synthesizes crisp spoken Telugu/English audio (`gTTS` primary -> optional Gemini TTS -> browser fallback metadata) |
| `POST /api/chat`, `/api/voice-turn`, `/api/photo-turn`, `/api/sessions/*` | Conversational chat, photo, STT, and session restore endpoints |

---

## Local Setup & Running

### Option 1: Single Command (`uvicorn main:app --reload`)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
cp .env.example .env   # Optional: set GEMINI_API_KEY (blank = full Offline Demo Mode)
uvicorn main:app --reload
```

Open **http://127.0.0.1:8000** in Chrome or Edge.

### Option 2: Docker Compose (Works Without `.env` in Demo Mode)

```bash
docker compose up --build
```

Open **http://localhost:8000** (or override port via `APP_PORT=8001 docker compose up --build`).

### Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

---

## Deploying to Render

1. Push this repository to GitHub (keep `.env` and `*.db` excluded via `.gitignore`).
2. In the **Render Dashboard**, create a **New Web Service** connected to your repository:
   - **Runtime:** `Python 3` (or `Docker` using the included `Dockerfile`)
   - **Build Command (Python native):** `pip install -r backend/requirements.txt`
   - **Start Command (Python native):** `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Configure **Environment Variables** in Render:
   - `GEMINI_API_KEY`: your Google AI Studio key (or set `DEMO_MODE=true` for demo deployment)
   - `DEMO_MODE`: `false`
   - `GEMINI_CHAT_MODEL`: `gemini-2.5-flash`
   - `GEMINI_FALLBACK_CHAT_MODEL`: `gemini-2.0-flash`
   - `GEMINI_TIMEOUT_SECONDS`: `6.0`
   - `ROUTER_URL`: `https://semantic-cache-router.onrender.com/ask` (optional)
   - `ROUTER_TIMEOUT_SECONDS`: `1.0`
   - `ENABLE_GTTS_DEMO_FALLBACK`: `true`
   - `SQLITE_DB_PATH`: `/var/data/kisanvoice.db` (if attaching a Render Persistent Disk mounted at `/var/data` so tracked cases persist across redeploys)
4. Click **Deploy Web Service** — Render's health check can point to `/api/health`.
