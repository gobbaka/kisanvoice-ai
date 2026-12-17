"""FastAPI entrypoint and API routes for KisanVoice AI."""

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, get_settings
from app.models import (
    CaseOutcomeRequest,
    CaseOutcomeResponse,
    CasesListResponse,
    ConversationTurnResponse,
    DiagnoseResponse,
    HealthResponse,
    LanguageCode,
    LanguageOption,
    SessionHistoryResponse,
    SessionRestoreRequest,
    TextTurnRequest,
    TTSRequest,
    TTSResponse,
)
from app.services.advisory_verifier import AdvisoryVerifier
from app.services.ai_assistant import AgriAssistantService
from app.services.case_tracker import CaseTracker
from app.services.diagnosis_service import DiagnosisService
from app.services.session_store import SessionStore
from app.services.speech import SpeechService, SpeechTranscriptionError, resolve_tts_language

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
    advisory_verifier = AdvisoryVerifier(active_settings.crop_guides_path)
    diagnosis_service = DiagnosisService(assistant_service, advisory_verifier)
    case_tracker = CaseTracker(active_settings.sqlite_db_path)

    app = FastAPI(
        title="KisanVoice AI",
        description="Closed-loop multilingual crop diagnosis & advisory system for Indian farmers",
        version="0.2.0",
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
    app.state.advisory_verifier = advisory_verifier
    app.state.diagnosis_service = diagnosis_service
    app.state.case_tracker = case_tracker

    @app.get("/api/health", response_model=HealthResponse)
    async def health_check() -> HealthResponse:
        mode = "gemini" if active_settings.is_gemini_enabled else "demo"
        try:
            db_status = case_tracker.check_health()
            metrics = case_tracker.get_metrics()
            total_cases = metrics.total_cases_diagnosed
        except Exception as exc:
            logger.warning("SQLite health check failed: %s", exc)
            db_status = "error"
            total_cases = 0

        return HealthResponse(
            status="ok",
            mode=mode,
            gemini_configured=active_settings.is_gemini_enabled,
            gemini_mode="Live" if active_settings.is_gemini_enabled else "Demo",
            db_status=db_status,
            total_tracked_cases=total_cases,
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
        """Synthesize natural spoken audio for a specific message with safe browser fallback."""
        try:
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
        except Exception as exc:
            logger.warning("Unexpected /api/tts error, returning safe browser fallback: %s", exc)
            return TTSResponse(
                tts_language=resolve_tts_language(payload.text, payload.language),
                tts_mode="browser",
                tts_voice="browser-female",
                tts_fallback_reason=f"tts_error:{type(exc).__name__}",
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

    @app.post("/api/diagnose", response_model=DiagnoseResponse)
    async def diagnose_crop(request: Request) -> DiagnoseResponse:
        """Closed-loop diagnosis endpoint supporting JSON or multipart image/audio uploads."""
        content_type = (request.headers.get("content-type") or "").lower()
        language: LanguageCode = "te-en"
        session_id: Optional[str] = None
        query_text = ""
        source = "text"
        transcription_mode = "text_input"
        image_bytes: bytes | None = None
        image_mime: str | None = None

        if "multipart/form-data" in content_type:
            form = await request.form()
            raw_lang = str(form.get("language") or "te-en")
            if raw_lang in ("te-IN", "te-en", "en-IN"):
                language = raw_lang  # type: ignore[assignment]
            raw_sid = form.get("session_id")
            session_id = str(raw_sid).strip() if raw_sid else None
            raw_query = form.get("query") or form.get("text") or ""
            query_text = str(raw_query).strip()
            browser_transcript = str(form.get("browser_transcript") or "").strip()

            upload_image = form.get("image")
            if isinstance(upload_image, UploadFile) or hasattr(upload_image, "read"):
                image_bytes, image_mime = await _read_validated_image(upload_image)  # type: ignore[arg-type]

            upload_audio = form.get("audio")
            if isinstance(upload_audio, UploadFile) or hasattr(upload_audio, "read"):
                audio_bytes = await upload_audio.read()  # type: ignore[union-attr]
                if len(audio_bytes) > MAX_AUDIO_BYTES:
                    raise HTTPException(
                        status_code=400,
                        detail="Audio recording is too large (max 10 MB). Please record a shorter message.",
                    )
                if audio_bytes or browser_transcript:
                    session_tmp = session_store.get_or_create(session_id=session_id, language=language)
                    try:
                        tr = await speech_service.transcribe_audio(
                            audio_bytes=audio_bytes,
                            mime_type=getattr(upload_audio, "content_type", None),
                            language=language,
                            browser_transcript=browser_transcript,
                            turn_index=len(session_tmp.messages) // 2,
                        )
                        query_text = tr.text
                        transcription_mode = tr.mode
                        source = "voice"
                    except SpeechTranscriptionError as exc:
                        raise HTTPException(status_code=422, detail=str(exc)) from exc
        else:
            try:
                body = await request.json()
            except Exception as exc:
                raise HTTPException(status_code=400, detail="Invalid JSON request body.") from exc
            if not isinstance(body, dict):
                raise HTTPException(status_code=400, detail="JSON body must be an object.")
            raw_lang = str(body.get("language") or "te-en")
            if raw_lang in ("te-IN", "te-en", "en-IN"):
                language = raw_lang  # type: ignore[assignment]
            raw_sid = body.get("session_id")
            session_id = str(raw_sid).strip() if raw_sid else None
            query_text = str(body.get("query") or body.get("text") or "").strip()

        if not query_text and image_bytes:
            source = "photo"
            transcription_mode = "photo_input"
            query_text = {
                "te-IN": "ఈ పంట ఫోటోను పరిశీలించి సాధ్యమైన కారణాలు మరియు సురక్షిత సూచనలు చెప్పండి.",
                "te-en": "Ee crop photo chusi possible causes mariyu safe next steps cheppandi.",
                "en-IN": "Please examine this crop photo and explain possible causes and safe next steps.",
            }[language]
        elif image_bytes and source == "text":
            source = "photo"

        if not query_text:
            raise HTTPException(
                status_code=400,
                detail="Please describe your crop problem or attach a crop photo.",
            )

        session = session_store.get_or_create(session_id=session_id, language=language)
        bundle = await diagnosis_service.diagnose(
            session=session,
            user_text=query_text,
            language=language,
            image_bytes=image_bytes,
            image_mime_type=image_mime,
        )

        session_store.add_message(
            session_id=session.session_id,
            role="user",
            text=query_text,
            language=language,
            source=source,
            transcription_mode=transcription_mode,
            has_image=bool(image_bytes),
        )
        session_store.add_message(
            session_id=session.session_id,
            role="assistant",
            text=bundle.ai_reply.reply_text,
            language=language,
            source="voice",
            detected_topic=bundle.ai_reply.detected_topic,
            follow_up_questions=bundle.ai_reply.follow_up_questions,
            assistant_mode=bundle.ai_reply.assistant_mode,
            router_telemetry=bundle.ai_reply.router_telemetry,
            references=bundle.ai_reply.references,
        )

        tracked_case = case_tracker.create_case(
            language=language,
            crop=bundle.verified.crop,
            symptom_query=query_text,
            diagnosis_summary=bundle.ai_reply.reply_text,
            detected_topic=bundle.ai_reply.detected_topic,
            tts_summary=bundle.tts_summary,
            treatment_steps=bundle.verified.treatment_steps,
            safe_dosage=bundle.verified.safe_dosage,
            safety_precautions=bundle.verified.safety_precautions,
            verification_tag=bundle.verified.verification_tag,
            verified_source=bundle.verified.verified_source,
            assistant_mode=bundle.ai_reply.assistant_mode,
            has_image=bool(image_bytes),
        )
        tts_lang = resolve_tts_language(bundle.tts_summary or bundle.ai_reply.reply_text, language)

        return DiagnoseResponse(
            case_id=tracked_case.case_id,
            status=tracked_case.status,
            followup_due_date=tracked_case.followup_due_date,
            crop=tracked_case.crop,
            detected_topic=tracked_case.detected_topic,
            diagnosis_summary=tracked_case.diagnosis_summary,
            treatment_steps=tracked_case.treatment_steps,
            safe_dosage=tracked_case.safe_dosage,
            safety_precautions=tracked_case.safety_precautions,
            verification_tag=tracked_case.verification_tag,
            verified_source=tracked_case.verified_source,
            tts_summary=tracked_case.tts_summary,
            tts_language=tts_lang,
            language=language,
            assistant_mode=bundle.ai_reply.assistant_mode,
            fallback_reason=bundle.ai_reply.fallback_reason,
            router_telemetry=bundle.ai_reply.router_telemetry,
            references=bundle.ai_reply.references,
            case=tracked_case,
        )

    @app.get("/api/cases", response_model=CasesListResponse)
    async def list_cases() -> CasesListResponse:
        """List all tracked farmer advisory cases and live impact metrics."""
        return CasesListResponse(
            cases=case_tracker.list_cases(),
            metrics=case_tracker.get_metrics(),
        )

    @app.post("/api/cases/{case_id}/outcome", response_model=CaseOutcomeResponse)
    async def record_case_outcome(
        case_id: str,
        payload: CaseOutcomeRequest,
    ) -> CaseOutcomeResponse:
        """Record farmer treatment outcome and auto-escalate with second-line guidance if needed."""
        existing = case_tracker.get_case(case_id)
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

        second_line_advice = advisory_verifier.build_escalation_advice(
            crop=existing.crop,
            symptom_query=existing.symptom_query,
            detected_topic=existing.detected_topic,
            outcome=payload.outcome,
            farmer_notes=payload.farmer_notes,
            language=existing.language,
        )
        updated = case_tracker.record_outcome(
            case_id=case_id,
            outcome=payload.outcome,
            farmer_notes=payload.farmer_notes,
            second_line_advice=second_line_advice,
        )
        if updated is None:
            raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

        return CaseOutcomeResponse(
            case=updated,
            metrics=case_tracker.get_metrics(),
        )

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
