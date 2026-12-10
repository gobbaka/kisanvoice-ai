"""Thread-safe in-memory conversation session store."""

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4

from app.models import (
    AssistantMode,
    EducationalReference,
    LanguageCode,
    MessageRecord,
    RouterTelemetry,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ConversationSession:
    """In-memory state for a farmer's conversation."""

    session_id: str
    language: LanguageCode = "te-en"
    created_at: str = field(default_factory=_utc_now_iso)
    updated_at: str = field(default_factory=_utc_now_iso)
    messages: list[MessageRecord] = field(default_factory=list)
    demo_context: dict[str, Any] = field(
        default_factory=lambda: {
            "crop": None,
            "topic": None,
            "turn_count": 0,
            "answered_details": [],
        }
    )


class SessionStore:
    """Bounded LRU store for active conversation sessions."""

    def __init__(self, max_sessions: int = 200, max_messages: int = 30) -> None:
        self._sessions: OrderedDict[str, ConversationSession] = OrderedDict()
        self._lock = Lock()
        self._max_sessions = max_sessions
        self._max_messages = max_messages

    def get_or_create(
        self,
        session_id: str | None = None,
        language: LanguageCode = "te-en",
    ) -> ConversationSession:
        """Fetch an existing session or create a new one."""
        with self._lock:
            if session_id and session_id in self._sessions:
                session = self._sessions[session_id]
                self._sessions.move_to_end(session_id)
                session.language = language
                session.updated_at = _utc_now_iso()
                return session

            resolved_id = session_id or uuid4().hex[:12]
            session = ConversationSession(session_id=resolved_id, language=language)
            self._sessions[resolved_id] = session
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return session

    def get(self, session_id: str) -> ConversationSession | None:
        """Return a session by ID without creating one."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session is not None:
                self._sessions.move_to_end(session_id)
            return session

    def add_message(
        self,
        session_id: str,
        role: str,
        text: str,
        language: LanguageCode,
        source: str = "voice",
        detected_topic: str | None = None,
        follow_up_questions: list[str] | None = None,
        transcription_mode: str | None = None,
        has_image: bool = False,
        assistant_mode: AssistantMode | None = None,
        router_telemetry: RouterTelemetry | None = None,
        references: list[EducationalReference] | None = None,
    ) -> MessageRecord:
        """Append a message to the session and return the stored record."""
        record = MessageRecord(
            id=uuid4().hex[:10],
            role=role,  # type: ignore[arg-type]
            text=text,
            language=language,
            timestamp=_utc_now_iso(),
            source=source,  # type: ignore[arg-type]
            detected_topic=detected_topic,
            follow_up_questions=follow_up_questions or [],
            transcription_mode=transcription_mode,
            has_image=has_image,
            assistant_mode=assistant_mode,
            router_telemetry=router_telemetry,
            references=references or [],
        )
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                session = ConversationSession(session_id=session_id, language=language)
                self._sessions[session_id] = session
            session.messages.append(record)
            if len(session.messages) > self._max_messages:
                session.messages = session.messages[-self._max_messages :]
            session.updated_at = _utc_now_iso()
        return record

    def clear(self, session_id: str) -> None:
        """Delete a session if it exists."""
        with self._lock:
            self._sessions.pop(session_id, None)

    def restore(
        self,
        session_id: str,
        language: LanguageCode,
        messages: list[MessageRecord],
    ) -> ConversationSession:
        """Restore messages for a reopened session if backend memory was reset."""
        with self._lock:
            existing = self._sessions.get(session_id)
            if existing is not None and existing.messages:
                existing.language = language
                existing.updated_at = _utc_now_iso()
                return existing

            session = ConversationSession(
                session_id=session_id,
                language=language,
                messages=list(messages[-self._max_messages :]),
            )
            self._sessions[session_id] = session
            self._sessions.move_to_end(session_id)
            while len(self._sessions) > self._max_sessions:
                self._sessions.popitem(last=False)
            return session
