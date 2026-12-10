"""Speech-to-text (STT) and text-to-speech (TTS) services."""

import asyncio
import base64
from dataclasses import dataclass
import io
import logging
import re
import time
from typing import Literal

from app.config import Settings, create_gemini_client
from app.models import LanguageCode, TTSMode

logger = logging.getLogger(__name__)

TELUGU_CHAR_RE = re.compile(r"[\u0C00-\u0C7F]")
GEMINI_TTS_DAILY_COOLDOWN_SECONDS = 24 * 60 * 60
GEMINI_TTS_RATE_LIMIT_COOLDOWN_SECONDS = 30.0
GEMINI_TTS_RETRY_SAFETY_SECONDS = 60.0
GTTS_FAILURE_COOLDOWN_SECONDS = 60.0
GTTS_TIMEOUT_SECONDS = 5.0


def _is_rate_limit_error(exc: Exception) -> bool:
    """Return True for HTTP 429 / quota / rate-limit errors."""
    msg = str(exc).lower()
    return (
        "429" in msg
        or "too_many_requests" in msg
        or "resource_exhausted" in msg
        or "rate limit" in msg
        or "quota" in msg
    )


def _is_daily_quota_error(exc: Exception) -> bool:
    """Return True when Gemini error details indicate exhausted daily quota."""
    msg = str(exc).lower()
    if not _is_rate_limit_error(exc) and "per day" not in msg and "daily" not in msg:
        return False
    return any(
        marker in msg
        for marker in (
            "per day",
            "per_day",
            "requests per day",
            "requests_per_day",
            "permodelperday",
            "daily",
            "limit: 0",
        )
    )


def _parse_retry_duration(value: str) -> float | None:
    if not re.fullmatch(r"\s*(?:\d+(?:\.\d+)?\s*[dhms]\s*)+\s*", value, re.IGNORECASE):
        return None
    scales = {"d": 86400, "h": 3600, "m": 60, "s": 1}
    components = re.findall(r"(\d+(?:\.\d+)?)\s*([dhms])", value, re.IGNORECASE)
    return sum(float(amount) * scales[unit.lower()] for amount, unit in components)


def _extract_retry_after_seconds(exc: Exception) -> float | None:
    response = getattr(exc, "response", None)
    headers = getattr(response, "headers", None)
    retry_after = headers.get("Retry-After") if headers is not None else None
    if retry_after is not None:
        try:
            delay = float(retry_after)
        except (TypeError, ValueError):
            delay = _parse_retry_duration(str(retry_after))
        if delay is not None and delay > 0:
            return delay

    raw = str(exc)
    retry_in = re.search(
        r"\bretry\s+in\s+((?:\d+(?:\.\d+)?\s*[dhms]\s*)+)",
        raw,
        re.IGNORECASE,
    )
    if retry_in:
        return _parse_retry_duration(retry_in.group(1))

    retry_delay = re.search(
        r"""["']retryDelay["']\s*:\s*["']([^"']+)""",
        raw,
        re.IGNORECASE,
    )
    if retry_delay:
        return _parse_retry_duration(retry_delay.group(1))
    return None


AGRI_CUSTOM_VOCABULARY = [
    "KisanVoice",
    "paddy",
    "mirchi",
    "chilli",
    "cotton",
    "tomato",
    "groundnut",
    "maize",
    "urea",
    "DAP",
    "potash",
    "NPK",
    "zinc sulfate",
    "thrips",
    "stem borer",
    "pink bollworm",
    "whitefly",
    "BPH",
    "brown plant hopper",
    "leaf curl",
    "yellowing",
    "drip irrigation",
    "neem oil",
    "acre",
    "వరి",
    "మిర్చి",
    "పత్తి",
    "టమాటా",
    "వేరుశనగ",
    "యూరియా",
    "డీఏపీ",
    "తెగులు",
    "పురుగు",
    "దోమ",
    "ముడత",
    "పసుపు",
    "ఎకరం",
]

SUPPORTED_GEMINI_AUDIO_MIMES = {
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mp3",
    "audio/mpeg",
    "audio/aiff",
    "audio/aac",
    "audio/ogg",
    "audio/flac",
    "audio/m4a",
    "audio/mp4",
    "audio/l16",
    "audio/opus",
    "audio/alaw",
    "audio/mulaw",
    "audio/webm",
}


class SpeechTranscriptionError(Exception):
    """Raised when recorded speech cannot be transcribed safely."""


@dataclass
class TranscriptionResult:
    """Output of speech-to-text processing."""

    text: str
    mode: str


@dataclass
class TTSResult:
    """Output of text-to-speech synthesis."""

    tts_language: Literal["te-IN", "en-IN"]
    tts_mode: TTSMode
    tts_voice: str | None = None
    tts_fallback_reason: str | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None


def sanitize_audio_mime_type(raw_mime: str | None) -> str:
    """Normalize browser MediaRecorder MIME strings for Gemini audio APIs."""
    base_mime = (raw_mime or "audio/webm").split(";")[0].strip().lower()
    alias_map = {
        "audio/x-wav": "audio/wav",
        "audio/wave": "audio/wav",
        "audio/mp4": "audio/m4a",
        "video/webm": "audio/webm",
    }
    normalized = alias_map.get(base_mime, base_mime)
    if normalized in SUPPORTED_GEMINI_AUDIO_MIMES:
        return normalized
    return "audio/webm"


def resolve_tts_language(text: str, language: LanguageCode) -> Literal["te-IN", "en-IN"]:
    """Pick Telugu or Indian English TTS voice based on language mode and script."""
    if language == "te-IN":
        return "te-IN"
    if language == "en-IN":
        return "en-IN"
    return "te-IN" if TELUGU_CHAR_RE.search(text) else "en-IN"


class SpeechService:
    """Handles speech-to-text transcription and text-to-speech synthesis."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None
        self._gemini_tts_disabled_until: float = 0.0
        self._gemini_tts_disable_reason: str | None = None
        self._gtts_disabled_until: float = 0.0
        self._gtts_disable_reason: str | None = None

    def _get_client(self):
        if self._client is None and self._settings.is_gemini_enabled:
            self._client = create_gemini_client(self._settings)
        return self._client

    async def transcribe_audio(
        self,
        audio_bytes: bytes,
        mime_type: str | None,
        language: LanguageCode,
        browser_transcript: str | None = None,
        turn_index: int = 0,
    ) -> TranscriptionResult:
        """Transcribe uploaded farmer audio via Gemini or graceful fallback."""
        clean_browser_text = (browser_transcript or "").strip()
        clean_mime = sanitize_audio_mime_type(mime_type)

        if self._settings.is_gemini_enabled and audio_bytes:
            try:
                transcript = await asyncio.to_thread(
                    self._transcribe_with_gemini,
                    audio_bytes,
                    clean_mime,
                    language,
                )
                if transcript:
                    return TranscriptionResult(text=transcript, mode="gemini_transcribe")
            except Exception as exc:
                logger.warning("Gemini transcription failed, falling back: %s", exc)

        if clean_browser_text:
            return TranscriptionResult(text=clean_browser_text, mode="browser_speech")

        raise SpeechTranscriptionError(
            "Could not transcribe speech from the recording. Please speak clearly and retry, or type your question."
        )

    def _transcribe_with_gemini(
        self,
        audio_bytes: bytes,
        mime_type: str,
        language: LanguageCode,
    ) -> str:
        """Call Gemini 3.5 Transcribe (with Gemini 4 Hydrogen audio fallback)."""
        client = self._get_client()
        if client is None:
            return ""

        encoded_audio = base64.b64encode(audio_bytes).decode("utf-8")
        lang_codes_map: dict[LanguageCode, list[str]] = {
            "te-IN": ["te-IN"],
            "en-IN": ["en-IN"],
            "te-en": ["te-IN", "en-IN"],
        }

        try:
            interaction = client.interactions.create(
                model=self._settings.gemini_transcribe_model,
                input=[
                    {
                        "type": "audio",
                        "data": encoded_audio,
                        "mime_type": mime_type,
                    }
                ],
                generation_config={
                    "transcription_config": {
                        "language_codes": lang_codes_map[language],
                        "custom_vocabulary": AGRI_CUSTOM_VOCABULARY,
                        "mode": "smart",
                    }
                },
                store=False,
                timeout=self._settings.gemini_timeout_seconds,
            )
            text = (interaction.output_text or "").strip()
            if text:
                return text
        except Exception as exc:
            logger.info("gemini-3.5-transcribe fallback to multimodal audio: %s", exc)

        language_hint = {
            "te-IN": "Telugu (te-IN)",
            "en-IN": "Indian English (en-IN)",
            "te-en": "Telugu and English mixed speech (Tenglish)",
        }[language]
        fallback_model = (
            self._settings.gemini_fallback_chat_model
            or self._settings.gemini_chat_model
        )
        interaction = client.interactions.create(
            model=fallback_model,
            input=[
                {
                    "type": "text",
                    "text": (
                        f"Transcribe this Indian farmer's spoken audio verbatim. "
                        f"Expected language: {language_hint}. "
                        "Preserve Telugu words in Telugu script and English words in English. "
                        "Return only the transcript text."
                    ),
                },
                {
                    "type": "audio",
                    "data": encoded_audio,
                    "mime_type": mime_type,
                },
            ],
            store=False,
            timeout=self._settings.gemini_timeout_seconds,
        )
        return (interaction.output_text or "").strip()

    def _resolve_gemini_tts_voice(self, tts_language: Literal["te-IN", "en-IN"]) -> str:
        """Return one consistent female voice ID per language."""
        if tts_language == "te-IN":
            return (self._settings.gemini_tts_voice_te or "").strip() or self._settings.gemini_tts_voice
        return (self._settings.gemini_tts_voice_en or "").strip() or self._settings.gemini_tts_voice

    async def synthesize_speech(self, text: str, language: LanguageCode) -> TTSResult:
        """Synthesize natural spoken Telugu (gTTS primary) or English with Gemini secondary fallback."""
        tts_language = resolve_tts_language(text, language)
        clean_text = re.sub(r"[*_`#]+", "", text).strip()
        if not clean_text:
            return TTSResult(
                tts_language=tts_language,
                tts_mode="browser",
                tts_voice="browser-female",
                tts_fallback_reason="empty_text",
            )

        fallback_reasons: list[str] = []

        # 1. Fast, reliable native voice via gTTS (especially clear Telugu accent without OS voice packs)
        if self._settings.enable_gtts_demo_fallback:
            now = time.monotonic()
            if now < self._gtts_disabled_until:
                reason = self._gtts_disable_reason or "gtts_cooldown"
                fallback_reasons.append(reason)
                logger.debug("Skipping gTTS during cooldown (%s)", reason)
            else:
                t0 = time.monotonic()
                try:
                    mp3_bytes = await asyncio.wait_for(
                        asyncio.to_thread(self._synthesize_with_gtts, clean_text, tts_language),
                        timeout=GTTS_TIMEOUT_SECONDS + 1,
                    )
                    if mp3_bytes:
                        latency_ms = int((time.monotonic() - t0) * 1000)
                        logger.info(
                            "gTTS synthesized %s audio (%d bytes in %dms)",
                            tts_language,
                            len(mp3_bytes),
                            latency_ms,
                        )
                        self._gtts_disabled_until = 0.0
                        self._gtts_disable_reason = None
                        return TTSResult(
                            tts_language=tts_language,
                            tts_mode="gtts",
                            tts_voice="gtts-female",
                            audio_base64=base64.b64encode(mp3_bytes).decode("utf-8"),
                            audio_mime_type="audio/mpeg",
                        )
                    fallback_reasons.append("gtts_empty_audio")
                except Exception as exc:
                    reason = f"gtts_{type(exc).__name__}"
                    self._gtts_disabled_until = (
                        time.monotonic() + GTTS_FAILURE_COOLDOWN_SECONDS
                    )
                    self._gtts_disable_reason = reason
                    fallback_reasons.append(reason)
                    logger.info(
                        "gTTS unavailable (%s), cooling down %ss and trying fallback",
                        type(exc).__name__,
                        int(GTTS_FAILURE_COOLDOWN_SECONDS),
                    )

        # 2. Optional secondary Gemini TTS when gTTS is disabled or unavailable
        now = time.monotonic()
        if self._settings.is_gemini_enabled:
            if now < self._gemini_tts_disabled_until:
                reason = self._gemini_tts_disable_reason or "gemini_quota_cooldown"
                fallback_reasons.append(reason)
                logger.debug("Skipping Gemini TTS during cooldown (%s)", reason)
            else:
                selected_voice = self._resolve_gemini_tts_voice(tts_language)
                try:
                    audio_bytes = await asyncio.to_thread(
                        self._synthesize_with_gemini,
                        clean_text,
                        tts_language,
                        selected_voice,
                    )
                    if audio_bytes:
                        self._gemini_tts_disabled_until = 0.0
                        self._gemini_tts_disable_reason = None
                        return TTSResult(
                            tts_language=tts_language,
                            tts_mode="gemini",
                            tts_voice=selected_voice,
                            tts_fallback_reason="+".join(fallback_reasons) or None,
                            audio_base64=base64.b64encode(audio_bytes).decode("utf-8"),
                            audio_mime_type="audio/wav",
                        )
                    fallback_reasons.append("gemini_empty_audio")
                except Exception as exc:
                    if _is_daily_quota_error(exc):
                        reason = "gemini_daily_quota_exhausted"
                        retry_after = _extract_retry_after_seconds(exc)
                        cooldown = (
                            retry_after + GEMINI_TTS_RETRY_SAFETY_SECONDS
                            if retry_after is not None
                            else GEMINI_TTS_DAILY_COOLDOWN_SECONDS
                        )
                        self._gemini_tts_disabled_until = (
                            time.monotonic() + cooldown
                        )
                        self._gemini_tts_disable_reason = reason
                    elif _is_rate_limit_error(exc):
                        reason = "gemini_rate_limited"
                        retry_after = _extract_retry_after_seconds(exc)
                        cooldown = (
                            retry_after + GEMINI_TTS_RETRY_SAFETY_SECONDS
                            if retry_after is not None
                            else GEMINI_TTS_RATE_LIMIT_COOLDOWN_SECONDS
                        )
                        self._gemini_tts_disabled_until = (
                            time.monotonic() + cooldown
                        )
                        self._gemini_tts_disable_reason = reason
                    else:
                        reason = type(exc).__name__
                    fallback_reasons.append(reason)
                    logger.warning("Gemini TTS failed, trying fallback (%s): %s", reason, exc)

        return TTSResult(
            tts_language=tts_language,
            tts_mode="browser",
            tts_voice="browser-female",
            tts_fallback_reason="+".join(fallback_reasons) or None,
        )

    def _synthesize_with_gemini(
        self,
        text: str,
        tts_language: Literal["te-IN", "en-IN"],
        voice_name: str | None = None,
    ) -> bytes:
        """Call Gemini 3.8 Flash-Lite TTS with a consistent voice and return WAV bytes."""
        client = self._get_client()
        if client is None:
            return b""

        primary_voice = voice_name or self._resolve_gemini_tts_voice(tts_language)
        candidate_voices = [primary_voice]
        fallback_voice = (self._settings.gemini_tts_voice or "Aoede").strip()
        if fallback_voice and fallback_voice not in candidate_voices:
            candidate_voices.append(fallback_voice)

        style = (
            "warm, respectful, clear Indian female agricultural advisor speaking Telugu naturally"
            if tts_language == "te-IN"
            else "warm, respectful, clear Indian female agricultural advisor speaking Indian English naturally"
        )
        last_exc: Exception | None = None
        for active_voice in candidate_voices:
            try:
                interaction = client.interactions.create(
                    model=self._settings.gemini_tts_model,
                    input=[
                        {
                            "type": "user_input",
                            "content": [
                                {
                                    "type": "text",
                                    "text": text,
                                    "annotations": [
                                        {
                                            "type": "speech_metadata",
                                            "style": style,
                                        }
                                    ],
                                }
                            ],
                        }
                    ],
                    response_format={"type": "audio"},
                    generation_config={
                        "speech_config": [
                            {"voice": active_voice},
                        ]
                    },
                    store=False,
                    timeout=self._settings.gemini_timeout_seconds,
                )
                if interaction.output_audio and interaction.output_audio.data:
                    return base64.b64decode(interaction.output_audio.data)
            except Exception as exc:
                last_exc = exc
                # Do not retry another voice if rate-limited/quota exhausted
                if _is_rate_limit_error(exc):
                    raise
                logger.info("Gemini TTS voice %s failed, trying fallback: %s", active_voice, exc)

        if last_exc is not None:
            raise last_exc
        return b""

    def _synthesize_with_gtts(
        self,
        text: str,
        tts_language: Literal["te-IN", "en-IN"],
    ) -> bytes:
        """Generate MP3 audio via gTTS when online in Demo Mode."""
        from gtts import gTTS

        lang_code = "te" if tts_language == "te-IN" else "en"
        buffer = io.BytesIO()
        tts = gTTS(
            text=text,
            lang=lang_code,
            tld="co.in",
            slow=False,
            timeout=GTTS_TIMEOUT_SECONDS,
        )
        tts.write_to_fp(buffer)
        return buffer.getvalue()
