"""Pydantic models for KisanVoice AI API requests and responses."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

LanguageCode = Literal["te-IN", "te-en", "en-IN"]
AssistantMode = Literal["gemini", "demo"]
TTSMode = Literal["gemini", "gtts", "browser"]


class EducationalReference(BaseModel):
    """Trusted external educational video or guide relevant to the turn."""

    title: str
    source: str
    url: str
    kind: Literal["video", "guide"] = "guide"


class RouterTelemetry(BaseModel):
    """Telemetry metadata returned by SemanticCache & Smart Model Router."""

    cache_hit: bool = False
    model_used: Optional[str] = None
    latency_ms: Optional[float] = None


class MessageRecord(BaseModel):
    """Single turn stored in a conversation session."""

    id: str
    role: Literal["user", "assistant"]
    text: str
    language: LanguageCode
    timestamp: str
    source: Literal["voice", "text", "suggestion", "photo"] = "voice"
    detected_topic: Optional[str] = None
    follow_up_questions: list[str] = Field(default_factory=list)
    transcription_mode: Optional[str] = None
    has_image: bool = False
    assistant_mode: Optional[AssistantMode] = None
    router_telemetry: Optional[RouterTelemetry] = None
    references: list[EducationalReference] = Field(default_factory=list)


class TextTurnRequest(BaseModel):
    """Request body for sending a text or suggested-reply turn."""

    session_id: Optional[str] = None
    text: str = Field(..., min_length=1, max_length=2000)
    language: LanguageCode = "te-en"
    source: Literal["text", "suggestion"] = "text"
    include_tts: bool = True


class TTSRequest(BaseModel):
    """Request body for on-demand text-to-speech synthesis."""

    text: str = Field(..., min_length=1, max_length=2000)
    language: LanguageCode = "te-en"


class TTSResponse(BaseModel):
    """Text-to-speech synthesis payload."""

    tts_language: Literal["te-IN", "en-IN"]
    tts_mode: TTSMode
    tts_voice: Optional[str] = None
    tts_fallback_reason: Optional[str] = None
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None


class ConversationTurnResponse(BaseModel):
    """Unified response returned after a voice or text interaction turn."""

    session_id: str
    transcript: str
    transcription_mode: str
    reply_text: str
    follow_up_questions: list[str] = Field(default_factory=list)
    detected_topic: str
    language: LanguageCode
    tts_language: Literal["te-IN", "en-IN"]
    tts_mode: TTSMode
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    assistant_mode: AssistantMode
    fallback_reason: Optional[str] = None
    router_telemetry: Optional[RouterTelemetry] = None
    references: list[EducationalReference] = Field(default_factory=list)
    history: list[MessageRecord] = Field(default_factory=list)


class SessionHistoryResponse(BaseModel):
    """Conversation history payload for a session."""

    session_id: str
    language: LanguageCode
    messages: list[MessageRecord] = Field(default_factory=list)


class SessionRestoreRequest(BaseModel):
    """Restore a persisted client session into backend memory after restart."""

    language: LanguageCode = "te-en"
    messages: list[MessageRecord] = Field(default_factory=list)


class LanguageOption(BaseModel):
    """Supported speech and response language descriptor."""

    code: LanguageCode
    label: str
    native_label: str
    description: str


class HealthResponse(BaseModel):
    """Health and capability status returned by /api/health."""

    status: Literal["ok"]
    mode: AssistantMode
    gemini_configured: bool
    supported_languages: list[LanguageOption]
