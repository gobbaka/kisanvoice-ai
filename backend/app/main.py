"""FastAPI entrypoint and API routes for KisanVoice AI."""

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.models import (
    ConversationTurnResponse,
    HealthResponse,
    LanguageCode,
    LanguageOption,
    SessionHistoryResponse,
    SessionRestoreRequest,
    TextTurnRequest,
    TTSRequest,
    TTSResponse,
)
from app.services.ai_assistant import AgriAssistantService
from app.services.session_store import SessionStore
from app.services.speech import SpeechService, SpeechTranscriptionError

ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_AUDIO_BYTES = 10 * 1024 * 1024

settings: Settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("kisanvoice")

SUPPORTED_LANGUAGES: list[LanguageOption] = [
    LanguageOption(
        code="te-IN",
        label="Telugu",
        native_label="తెలుగు",
        description="Speak and listen in natural Telugu",
    ),
    LanguageOption(
        code="te-en",
        label="Tenglish",
        native_label="తెలుగు + English",
        description="Mixed Telugu-English farmer speech",
    ),
    LanguageOption(
        code="en-IN",
        label="English",
        native_label="English (India)",
        description="Speak and listen in Indian English",
    ),
]


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Application factory for KisanVoice AI."""
    active_settings = custom_settings or get_settings()
    session_store = SessionStore(
        max_sessions=active_settings.max_sessions,
        max_messages=active_settings.max_history_messages,
    )
    speech_service = SpeechService(active_settings)
    assistant_service = AgriAssistantService(active_settings)

    app = FastAPI(
        title="KisanVoice AI",
        description="Voice-first multilingual agricultural assistant for Indian farmers",
        version="0.1.0",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.settings = active_settings
    app.state.session_store = session_store
    app.state.speech_service = speech_service
    app.state.assistant_service = assistant_service

    @app.get("/api/health", response_model=HealthResponse)
    async def health_check() -> HealthResponse:
        mode = "gemini" if active_settings.is_gemini_enabled else "demo"
        return HealthResponse(
            status="ok",
            mode=mode,
            gemini_configured=active_settings.is_gemini_enabled,
            supported_languages=SUPPORTED_LANGUAGES,
        )

    @app.post("/api/voice-turn", response_model=ConversationTurnResponse)
    async def voice_turn(
        audio: UploadFile = File(...),
        language: LanguageCode = Form("te-en"),
        session_id: Optional[str] = Form(None),
        browser_transcript: Optional[str] = Form(None),
        include_tts: bool = Form(True),
        image: Optional[UploadFile] = File(None),
    ) -> ConversationTurnResponse:
        """Process a recorded farmer audio turn (with optional photo): STT -> AI -> TTS."""
        audio_bytes = await audio.read()
        if len(audio_bytes) > MAX_AUDIO_BYTES:
            raise HTTPException(
                status_code=400,
                detail="Audio recording is too large (max 10 MB). Please record a shorter message.",
            )
        if not audio_bytes and not (browser_transcript and browser_transcript.strip()):
            raise HTTPException(
                status_code=400,
                detail="Empty audio recording received. Please tap the mic and speak clearly.",
            )

        image_bytes, image_mime = await _read_validated_image(image)
        session = session_store.get_or_create(session_id=session_id, language=language)
        turn_idx = len(session.messages) // 2

        try:
            transcription = await speech_service.transcribe_audio(
                audio_bytes=audio_bytes,
                mime_type=audio.content_type,
                language=language,
                browser_transcript=browser_transcript,
                turn_index=turn_idx,
            )
        except SpeechTranscriptionError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        return await _complete_conversation_turn(
            session=session,
            user_text=transcription.text,
            transcription_mode=transcription.mode,
            source="voice",
            language=language,
            include_tts=include_tts,
            session_store=session_store,
            assistant_service=assistant_service,
            speech_service=speech_service,
            image_bytes=image_bytes,
            image_mime_type=image_mime,
        )

    @app.post("/api/photo-turn", response_model=ConversationTurnResponse)
    async def photo_turn(
        image: UploadFile = File(...),
        text: str = Form(""),
        language: LanguageCode = Form("te-en"),
        session_id: Optional[str] = Form(None),
        include_tts: bool = Form(True),
    ) -> ConversationTurnResponse:
        """Process a farmer photo question (multipart image + optional text): AI -> TTS."""
        image_bytes, image_mime = await _read_validated_image(image, required=True)
        clean_text = text.strip() or {
            "te-IN": "ఈ పంట ఫోటోను పరిశీలించి సాధ్యమైన కారణాలు మరియు సురక్షిత సూచనలు చెప్పండి.",
            "te-en": "Ee crop photo chusi possible causes mariyu safe next steps cheppandi.",
            "en-IN": "Please examine this crop photo and explain possible causes and safe next steps.",
        }[language]

        session = session_store.get_or_create(session_id=session_id, language=language)
        return await _complete_conversation_turn(
            session=session,
            user_text=clean_text,
            transcription_mode="photo_input",
            source="photo",
            language=language,
            include_tts=include_tts,
            session_store=session_store,
            assistant_service=assistant_service,
            speech_service=speech_service,
            image_bytes=image_bytes,
            image_mime_type=image_mime,
        )

    @app.post("/api/chat", response_model=ConversationTurnResponse)
    async def text_turn(payload: TextTurnRequest) -> ConversationTurnResponse:
        """Process a typed or quick-reply turn: AI -> TTS."""
        clean_text = payload.text.strip()
        if not clean_text:
            raise HTTPException(status_code=400, detail="Message text cannot be empty.")

        session = session_store.get_or_create(
            session_id=payload.session_id,
            language=payload.language,
        )

        return await _complete_conversation_turn(
            session=session,
            user_text=clean_text,
            transcription_mode="text_input",
            source=payload.source,
            language=payload.language,
            include_tts=payload.include_tts,
            session_store=session_store,
            assistant_service=assistant_service,
            speech_service=speech_service,
        )

    @app.post("/api/tts", response_model=TTSResponse)
    async def synthesize_tts(payload: TTSRequest) -> TTSResponse:
        """Synthesize natural spoken audio for a specific message."""
        tts_result = await speech_service.synthesize_speech(
            text=payload.text,
            language=payload.language,
        )
        return TTSResponse(
            tts_language=tts_result.tts_language,
            tts_mode=tts_result.tts_mode,
            tts_voice=tts_result.tts_voice,
            tts_fallback_reason=tts_result.tts_fallback_reason,
            audio_base64=tts_result.audio_base64,
            audio_mime_type=tts_result.audio_mime_type,
        )

    @app.get("/api/sessions/{session_id}", response_model=SessionHistoryResponse)
    async def get_session_history(session_id: str) -> SessionHistoryResponse:
        """Retrieve conversation history for a session."""
        session = session_store.get(session_id)
        if session is None:
            return SessionHistoryResponse(session_id=session_id, language="te-en", messages=[])
        return SessionHistoryResponse(
            session_id=session.session_id,
            language=session.language,
            messages=session.messages,
        )

    @app.post("/api/sessions/{session_id}/restore", response_model=SessionHistoryResponse)
    async def restore_session_history(
        session_id: str,
        payload: SessionRestoreRequest,
    ) -> SessionHistoryResponse:
        """Restore a persisted conversation session into backend memory."""
        session = session_store.restore(
            session_id=session_id,
            language=payload.language,
            messages=payload.messages,
        )
        return SessionHistoryResponse(
            session_id=session.session_id,
            language=session.language,
            messages=session.messages,
        )

    @app.delete("/api/sessions/{session_id}")
    async def clear_session(session_id: str) -> dict[str, str]:
        """Clear a conversation session."""
        session_store.clear(session_id)
        return {"status": "cleared", "session_id": session_id}

    frontend_dir: Path = active_settings.frontend_dir
    if frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

        @app.get("/", include_in_schema=False)
        async def serve_index() -> FileResponse:
            return FileResponse(str(frontend_dir / "index.html"))

    return app


async def _read_validated_image(
    image: Optional[UploadFile],
    required: bool = False,
) -> tuple[bytes | None, str | None]:
    """Validate and read an optional or required uploaded crop image."""
    if image is None:
        if required:
            raise HTTPException(status_code=400, detail="Please select or capture a photo.")
        return None, None

    raw_mime = (image.content_type or "").split(";")[0].strip().lower()
    if raw_mime == "image/jpg":
        raw_mime = "image/jpeg"
    if raw_mime not in ALLOWED_IMAGE_MIMES:
        raise HTTPException(
            status_code=400,
            detail="Unsupported image format. Please upload a JPG, PNG, or WebP photo.",
        )

    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Uploaded image file is empty.")
    if len(image_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=400,
            detail="Image is too large (max 5 MB). Please choose a smaller photo.",
        )
    return image_bytes, raw_mime


async def _complete_conversation_turn(
    *,
    session,
    user_text: str,
    transcription_mode: str,
    source: str,
    language: LanguageCode,
    include_tts: bool,
    session_store: SessionStore,
    assistant_service: AgriAssistantService,
    speech_service: SpeechService,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> ConversationTurnResponse:
    """Store user message, generate AI follow-up reply, synthesize TTS, and return turn state."""
    ai_reply = await assistant_service.generate_reply(
        session=session,
        user_text=user_text,
        language=language,
        image_bytes=image_bytes,
        image_mime_type=image_mime_type,
    )

    session_store.add_message(
        session_id=session.session_id,
        role="user",
        text=user_text,
        language=language,
        source=source,
        transcription_mode=transcription_mode,
        has_image=bool(image_bytes),
    )
    session_store.add_message(
        session_id=session.session_id,
        role="assistant",
        text=ai_reply.reply_text,
        language=language,
        source="voice",
        detected_topic=ai_reply.detected_topic,
        follow_up_questions=ai_reply.follow_up_questions,
        assistant_mode=ai_reply.assistant_mode,
        router_telemetry=ai_reply.router_telemetry,
        references=ai_reply.references,
    )

    if include_tts:
        try:
            tts_result = await speech_service.synthesize_speech(
                text=ai_reply.reply_text,
                language=language,
            )
        except Exception as exc:
            from app.services.speech import TTSResult, resolve_tts_language

            logger.warning("TTS synthesis failed, falling back to browser speech: %s", exc)
            tts_result = TTSResult(
                tts_language=resolve_tts_language(ai_reply.reply_text, language),
                tts_mode="browser",
            )
    else:
        from app.services.speech import TTSResult, resolve_tts_language

        tts_result = TTSResult(
            tts_language=resolve_tts_language(ai_reply.reply_text, language),
            tts_mode="browser",
        )

    updated_session = session_store.get_or_create(session.session_id, language)

    return ConversationTurnResponse(
        session_id=session.session_id,
        transcript=user_text,
        transcription_mode=transcription_mode,
        reply_text=ai_reply.reply_text,
        follow_up_questions=ai_reply.follow_up_questions,
        detected_topic=ai_reply.detected_topic,
        language=language,
        tts_language=tts_result.tts_language,
        tts_mode=tts_result.tts_mode,
        audio_base64=tts_result.audio_base64,
        audio_mime_type=tts_result.audio_mime_type,
        assistant_mode=ai_reply.assistant_mode,
        fallback_reason=ai_reply.fallback_reason,
        router_telemetry=ai_reply.router_telemetry,
        references=ai_reply.references,
        history=list(updated_session.messages),
    )


app = create_app()
