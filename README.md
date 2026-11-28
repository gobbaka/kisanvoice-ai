# KisanVoice AI

**KisanVoice AI** is a voice-first, mobile-friendly agricultural assistant built for Indian farmers supporting **Telugu (`తెలుగు`)**, **Tenglish (`తెలుగు + English`)**, and **Indian English (`en-IN`)**.

## Problem Statement

Many smallholder farmers face language, literacy, and UX barriers when seeking timely crop, pest, soil, and irrigation guidance. Existing tools often rely on dense English text forms or rigid menus. **KisanVoice AI** lets farmers speak naturally in Telugu, Tenglish, or English, attach a crop photo, hear clear spoken responses, and verify guidance safely with local agricultural officers.

---

## Main Features

- **Voice-First Chat Interface with Auto-Stop (VAD):** Large mobile thumb-sized mic button with ambient noise calibration, automatic stop after ~1.7 seconds of post-speech silence, manual stop, live audio level meter, and recording timer.
- **Multilingual Support (`te-IN`, `te-en`, `en-IN`):** Localized Telugu and English essential UI controls, Telugu/Tenglish/English speech-to-text (`gemini-3.5-transcribe` with agricultural vocabulary + browser `SpeechRecognition` fallback), and natural spoken replies.
- **Photo-Based Crop Assistance:** Capture or attach a crop/leaf/pest/soil photo (`JPG`/`PNG`/`WebP`, compressed client-side up to 5 MB) alongside text or voice queries. Communicates uncertainty clearly when images are blurry or ambiguous; in offline Demo Mode, explicitly reports that photo inspection requires Live Gemini AI instead of fabricating a diagnosis.
- **Consistent Voice & TTS Fallback:** Standardized female advisor persona across Gemini TTS (`te-in-advisor-1` / `en-in-advisor-2` / `Aoede`), remote `gTTS`, and browser `speechSynthesis`, with an explicit **Retry Audio** control if playback is blocked or fails.
- **Verified Educational References:** Surfaces up to 2 relevant **PJTSAU** and **ICAR / ICAR-CRIDA** video/guide links when matched to the farmer's crop or pest issue, and omits the section otherwise.
- **Persistent Chat History:** Multi-conversation history stored in browser `localStorage` (`kisanvoice_conversations_v1`), reopenable from the **History** drawer and synced back to the backend session store via `/api/sessions/{session_id}/restore`.
- **Agricultural Safety Advisory:** Persistent non-intrusive advisory note in both English and Telugu reminding farmers to verify pesticide use and dosage with their local **RBK, KVK, or agricultural officer**.

---

## Architecture & Folder Structure

- **Backend (`backend/app/`):** Python **FastAPI** serving REST APIs and static frontend files.
  - **Gemini AI Mode** (`GEMINI_API_KEY` configured, `DEMO_MODE=false`): Uses `google-genai` Interactions API (`v1beta`, 10s timeout, single-attempt fail-fast) with `gemini-3.5-flash-lite` (chat + image analysis), `gemini-3.5-transcribe` (STT), and `gemini-3.8-flash-lite-tts` (TTS).
  - **Demo Mode** (`GEMINI_API_KEY` empty or `DEMO_MODE=true`): Multi-turn rule-based agricultural engine + browser `SpeechRecognition` (no silent sample substitution on failed speech; returns HTTP `422` for retry) + browser `speechSynthesis` fallback (`gTTS` is enabled by default and requires internet).
- **Frontend (`frontend/`):** Vanilla HTML/CSS/JS mobile-first web app (`MediaRecorder`, Web Audio `AnalyserNode` VAD, `SpeechRecognition`, `speechSynthesis`, canvas image compression, `localStorage` persistence).

```text
kisanvoice-ai/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI routes, upload validation & static serving
│   │   ├── config.py                # Environment settings & Gemini client factory
│   │   ├── models.py                # Pydantic request/response schemas
│   │   └── services/
│   │       ├── ai_assistant.py      # Gemini 3.5 Flash-Lite (chat/vision) + Demo engine
│   │       ├── speech.py            # Gemini STT/TTS + gTTS & browser TTS fallback
│   │       ├── references.py        # Verified ICAR & PJTSAU educational links
│   │       └── session_store.py     # In-memory session store + restore support
│   └── requirements.txt
├── frontend/
│   ├── index.html                   # Mobile-first voice & photo UI
│   ├── styles.css                   # High-contrast agricultural theme
│   └── app.js                       # VAD mic recording, TTS fallback, history & i18n
├── tests/
│   └── test_api.py                  # API, safety, fallback, photo & restore tests
├── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## Supported Languages

| Code | Label | Native Label | Behavior |
|---|---|---|---|
| `te-IN` | Telugu | తెలుగు | Localized Telugu UI, Telugu STT, Telugu spoken & text advice |
| `te-en` | Tenglish | తెలుగు + English | Telugu-English mixed speech & responses |
| `en-IN` | English | English (India) | Indian English UI, STT, and spoken/text advice |

---

## API Endpoints

| Method & Path | Purpose |
|---|---|
| `GET /api/health` | Health status, active mode (`gemini` or `demo`), supported languages |
| `POST /api/voice-turn` | Multipart audio (`<=10 MB`) + optional `image` (`<=5 MB`) + `browser_transcript` -> STT -> AI -> optional TTS (`422` if speech cannot be transcribed) |
| `POST /api/photo-turn` | Multipart `image` (`JPG`/`PNG`/`WebP`, `<=5 MB`) + optional `text` -> AI -> optional TTS |
| `POST /api/chat` | JSON text turn -> AI -> optional TTS |
| `POST /api/tts` | On-demand speech synthesis (`gemini` -> `gTTS` -> `browser` metadata) |
| `GET /api/sessions/{session_id}` | Fetch in-memory conversation history |
| `POST /api/sessions/{session_id}/restore` | Restore persisted client conversation history into backend session memory |
| `DELETE /api/sessions/{session_id}` | Clear a backend conversation session |

---

## Photo Diagnosis Workflow & Limitations

1. Farmer taps the camera button next to the text box to capture or select a photo (`JPG`/`PNG`/`WebP`), previews it, and submits via text or voice.
2. Frontend resizes/compresses large photos (max `1280px` JPEG) before upload; backend enforces a `5 MB` limit.
3. With `GEMINI_API_KEY` configured, `gemini-3.5-flash-lite` inspects visible symptoms, notes uncertainty if the photo is blurry or ambiguous, and avoids claiming a definite diagnosis from unclear images.
4. **Demo Mode Limitation:** Without `GEMINI_API_KEY`, the backend does **not** fake image analysis—it explicitly informs the farmer that photo inspection requires Live Gemini AI.

---

## Voice Pipeline & TTS Fallback

- **STT:** Uses `gemini-3.5-transcribe` when Gemini is enabled, falling back to `gemini-3.5-flash-lite` multimodal audio or browser `SpeechRecognition`. If neither produces a transcript, `/api/voice-turn` returns HTTP `422` so the farmer can retry or type—never substituting fake sample questions.
- **TTS:** Text responses render immediately; audio plays via `/api/tts` with this fallback chain:
  1. **Gemini TTS** (`gemini-3.8-flash-lite-tts`: `te-in-advisor-1` for Telugu, `en-in-advisor-2` for English, fallback `Aoede`)
  2. **`gTTS`** (`lang="te"` / `"en"`, `tld="co.in"`, `slow=False`, `5s` timeout; requires outbound internet and is enabled by default)
  3. **Browser `speechSynthesis`** (last fallback; deterministic voice selection per language, `rate=1.08`, `pitch=1.0`)
  - If browser playback fails or autoplay is blocked, an explicit **Retry Audio** button appears without blocking the text reply.

---

## Chat History Behaviour

- Every turn is persisted in browser `localStorage` (`kisanvoice_conversations_v1`, up to 25 conversations) with session ID, title, timestamps, language, messages, and references (no API keys or binary images are stored in `localStorage`).
- Refreshing the browser restores the active conversation; opening **History** lets the farmer reopen or delete past conversations; **New Chat** preserves earlier conversations and starts a fresh session.
- Reopening a saved conversation after a container restart automatically calls `POST /api/sessions/{session_id}/restore` so multi-turn AI context continues seamlessly.

---

## Quick Start with Docker Compose (Works Out-of-the-Box in Demo Mode)

No `.env` file or API key is required to run in **Demo Mode**:

```bash
docker compose up --build
```

Open **http://localhost:8000** in Chrome or Edge.

If port `8000` is already in use on your machine, override `APP_PORT`:
```powershell
# Windows PowerShell
$env:APP_PORT="8001"
docker compose up --build
```

### Enabling Gemini AI (Optional)

1. Copy `.env.example` to `.env` (never commit `.env` or place real keys in `.env.example`):
   ```bash
   cp .env.example .env
   ```
2. Set `GEMINI_API_KEY` in `.env` and keep `DEMO_MODE=false`.
3. Rebuild or recreate the container:
   ```bash
   docker compose up --build -d
   ```

> **Microphone access note:** Browsers require `http://localhost` or `https://` for `getUserMedia` microphone recording.

---

## Local Development & Tests (Without Docker)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

Run automated tests:
```bash
pytest -v
```

---

## 30-Second Farmer Demo Script

1. **Select Telugu (`తెలుగు`) or `Tenglish`** at the top — notice UI labels and the RBK/KVK safety advisory update immediately.
2. **Tap the green microphone button** and say: *"నా మిర్చి తోటలో ఆకులు ముడత పడుతున్నాయి"* (or *"My paddy leaves are turning yellow"*). Pause ~2 seconds — the mic stops automatically via VAD.
3. **Read & listen:** The AI response appears immediately, speaks in a consistent female voice, and shows a relevant **PJTSAU / ICAR** reference link below the reply.
4. **Attach a leaf photo** using the camera button, add a short note, and send to demonstrate multimodal crop guidance (or transparent Demo Mode limitation).
5. **Open History / refresh page:** Reload the browser and open **History** to show the saved conversation persists and reopens cleanly.

---

## Honest Limitations

- **REST Request/Response (Not WebSocket Gemini Live):** Uses `MediaRecorder` -> REST `/api/voice-turn` -> `/api/tts` rather than bidirectional WebSocket `interactions.connect()` (`gemini-3.8-live`) streaming.
- **Gemini TTS Free Tier Quota:** `gemini-3.8-flash-lite-tts` is capped at 10 requests/day on the Gemini Free Tier; subsequent turns automatically fall back to `gTTS` (requires internet) or browser `speechSynthesis` (depends on voices installed in the user's browser/OS).
- **Session Storage:** Backend sessions are in-memory (`SessionStore`) and rely on browser `localStorage` + `/restore` for persistence across restarts (no external database).
- **Photo Thumbnails Across Refresh:** To avoid exceeding `localStorage` quotas, reopened photo turns after a page refresh display a `Photo attached` badge rather than the raw image thumbnail.
