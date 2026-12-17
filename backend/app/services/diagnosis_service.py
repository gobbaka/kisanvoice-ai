"""Closed-loop diagnosis orchestrator combining AI diagnosis and local guide verification."""

from dataclasses import dataclass
import re

from app.models import LanguageCode
from app.services.advisory_verifier import AdvisoryVerifier, VerifiedAdvisory
from app.services.ai_assistant import AgriAssistantService, AssistantReply
from app.services.session_store import ConversationSession

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?।])\s+")


def build_tts_summary(text: str, max_sentences: int = 3, max_chars: int = 260) -> str:
    """Condense diagnosis text into 2-3 crisp sentences suitable for fast TTS playback."""
    cleaned = re.sub(r"[*_`#]+", "", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""

    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(cleaned) if p.strip()]
    if not parts:
        return cleaned[:max_chars].strip()

    chosen: list[str] = []
    for sentence in parts[:max_sentences]:
        candidate = " ".join(chosen + [sentence]).strip()
        if chosen and len(candidate) > max_chars:
            break
        chosen.append(sentence)

    summary = " ".join(chosen).strip() if chosen else parts[0][:max_chars].strip()
    return summary


@dataclass
class DiagnosisBundle:
    """Combined AI diagnosis, grounded advisory verification, and TTS summary."""

    ai_reply: AssistantReply
    verified: VerifiedAdvisory
    tts_summary: str


class DiagnosisService:
    """Coordinates query/image diagnosis with grounded local agricultural verification."""

    def __init__(
        self,
        assistant_service: AgriAssistantService,
        verifier: AdvisoryVerifier,
    ) -> None:
        self._assistant = assistant_service
        self._verifier = verifier

    async def diagnose(
        self,
        *,
        session: ConversationSession,
        user_text: str,
        language: LanguageCode,
        image_bytes: bytes | None = None,
        image_mime_type: str | None = None,
    ) -> DiagnosisBundle:
        """Run AI/Demo diagnosis and ground the result in verified crop guides."""
        ai_reply = await self._assistant.generate_reply(
            session=session,
            user_text=user_text,
            language=language,
            image_bytes=image_bytes,
            image_mime_type=image_mime_type,
        )
        verified = self._verifier.verify(
            user_text=user_text,
            diagnosis_summary=ai_reply.reply_text,
            detected_topic=ai_reply.detected_topic,
            language=language,
        )
        tts_summary = build_tts_summary(ai_reply.reply_text, max_sentences=3, max_chars=260)
        return DiagnosisBundle(
            ai_reply=ai_reply,
            verified=verified,
            tts_summary=tts_summary,
        )
