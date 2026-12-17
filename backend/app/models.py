"""Pydantic models for KisanVoice AI API requests and responses."""

from typing import Literal, Optional
from pydantic import BaseModel, Field

LanguageCode = Literal["te-IN", "te-en", "en-IN"]
AssistantMode = Literal["gemini", "demo"]
TTSMode = Literal["gemini", "gtts", "browser"]
CaseStatus = Literal["Awaiting Follow-up", "Worked", "Needs Escalation"]
CaseOutcome = Literal["worked", "partial", "not_worked"]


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
    gemini_mode: Literal["Live", "Demo"] = "Demo"
    db_status: str = "connected"
    total_tracked_cases: int = 0
    supported_languages: list[LanguageOption]


class CaseRecord(BaseModel):
    """Persisted closed-loop crop diagnosis and treatment follow-up record."""

    case_id: str
    created_at: str
    updated_at: str
    followup_due_date: str
    language: LanguageCode
    crop: str
    symptom_query: str
    diagnosis_summary: str
    detected_topic: str
    tts_summary: str
    treatment_steps: list[str] = Field(default_factory=list)
    safe_dosage: str
    safety_precautions: str
    verification_tag: str
    verified_source: str
    assistant_mode: AssistantMode
    has_image: bool = False
    status: CaseStatus = "Awaiting Follow-up"
    outcome: Optional[CaseOutcome] = None
    farmer_notes: str = ""
    second_line_advice: Optional[str] = None
    officer_consultation_flagged: bool = False


class ImpactMetrics(BaseModel):
    """Aggregated treatment verification & recovery metrics."""

    total_cases_diagnosed: int = 0
    treatments_verified: int = 0
    outcomes_recorded: int = 0
    worked_cases: int = 0
    escalated_cases: int = 0
    awaiting_followup_cases: int = 0
    recovery_success_rate: float = 0.0


class DiagnoseResponse(BaseModel):
    """Structured closed-loop diagnosis response returned by POST /api/diagnose."""

    case_id: str
    status: CaseStatus
    followup_due_date: str
    crop: str
    detected_topic: str
    diagnosis_summary: str
    treatment_steps: list[str] = Field(default_factory=list)
    safe_dosage: str
    safety_precautions: str
    verification_tag: str
    verified_source: str
    tts_summary: str
    tts_language: Literal["te-IN", "en-IN"]
    language: LanguageCode
    assistant_mode: AssistantMode
    fallback_reason: Optional[str] = None
    router_telemetry: Optional[RouterTelemetry] = None
    references: list[EducationalReference] = Field(default_factory=list)
    case: CaseRecord


class CasesListResponse(BaseModel):
    """List of tracked cases and live impact metrics returned by GET /api/cases."""

    cases: list[CaseRecord] = Field(default_factory=list)
    metrics: ImpactMetrics


class CaseOutcomeRequest(BaseModel):
    """Farmer outcome check-in payload for POST /api/cases/{case_id}/outcome."""

    outcome: CaseOutcome
    farmer_notes: str = Field(default="", max_length=1000)


class CaseOutcomeResponse(BaseModel):
    """Updated case record and metrics after recording farmer outcome."""

    case: CaseRecord
    metrics: ImpactMetrics
