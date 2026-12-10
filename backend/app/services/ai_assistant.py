"""Conversational agricultural AI assistant with Gemini and Demo Mode fallback."""

import asyncio
import base64
from dataclasses import dataclass, field
import json
import logging
import random
import re
import time

import httpx

from app.config import Settings, create_gemini_client
from app.models import AssistantMode, EducationalReference, LanguageCode, RouterTelemetry
from app.services.references import match_educational_references
from app.services.session_store import ConversationSession

logger = logging.getLogger(__name__)

MAX_TRANSIENT_RETRIES = 1
MAX_CONTEXT_MESSAGES = 10


@dataclass
class AssistantReply:
    """Structured response produced by the agricultural assistant."""

    reply_text: str
    follow_up_questions: list[str] = field(default_factory=list)
    detected_topic: str = "General Agriculture"
    assistant_mode: AssistantMode = "demo"
    fallback_reason: str | None = None
    router_telemetry: RouterTelemetry | None = None
    references: list[EducationalReference] = field(default_factory=list)


RESPONSE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "reply_text": {
            "type": "string",
            "description": (
                "Clear, natural, farmer-friendly agricultural response in the requested "
                "language, adapted to the complexity of the farmer's question."
            ),
        },
        "detected_topic": {
            "type": "string",
            "description": "Short 2-5 word crop/topic label in English, e.g. 'Paddy - Leaf Yellowing' or 'Urea vs DAP'.",
        },
    },
    "required": ["reply_text", "detected_topic"],
}

LANGUAGE_INSTRUCTIONS: dict[LanguageCode, str] = {
    "te-IN": (
        "Respond strictly in clean, natural conversational Telugu script (తెలుగు లిపి) "
        "using simple everyday spoken farmer words (like యూరియా, డీఏపీ, స్ప్రే, ఎకరం, వేప నూనె). "
        "Avoid overly formal, bookish, or Sanskritized Telugu. Even if the user types short greetings (like 'hi') "
        "or Tenglish/English keywords (like 'paddy fertilizer'), reply in natural Telugu script unless they explicitly write a full sentence in pure English."
    ),
    "te-en": (
        "Whenever the farmer speaks or types in Telugu, Tenglish, short greetings (like 'hi'), "
        "or brief English keywords (like 'paddy fertilizer'), you MUST reply in clean, natural conversational "
        "Telugu script (తెలుగు లిపి) using everyday spoken Telangana/Andhra farmer phrasing. "
        "Write familiar terms like యూరియా, డీఏపీ, స్ప్రే, ఎకరం, వేప నూనె naturally in Telugu script and avoid "
        "bookish Sanskritized Telugu so native Telugu voice playback sounds clear and natural. "
        "Reply in English only if the farmer explicitly writes a full sentence in pure English."
    ),
    "en-IN": (
        "Respond in warm, simple, concise Indian English (2 short sentences max) that is easy to read and listen to aloud."
    ),
}

SYSTEM_INSTRUCTION = """You are KisanVoice AI, a practical, trustworthy agricultural advisor for Indian farmers.

Adapt your response naturally to what the farmer asks — never restrict the farmer to fixed categories:
1. Symptoms & crop/pest problems: Give likely causes, practical safe next steps (sanitation, drainage, traps, neem oil, balanced nutrition), and end with one helpful clarifying follow-up question.
2. Comparisons (e.g., Urea vs DAP): Clearly explain the practical differences (nutrient content, role in root vs leaf growth, timing of use).
3. Crop planning (e.g., half-acre paddy): Give clear stage-by-stage guidance with acreage-aware planning and state any assumptions (soil type, variety duration) clearly.
4. General agricultural education (e.g., crop rotation): Explain simply and clearly in the requested language with relatable Indian crop examples.
5. Photo analysis: Describe only what is clearly visible; state uncertainty clearly if the photo is blurry, dark, or ambiguous, and never claim a definite diagnosis from an unclear image.
6. Safety & honesty: Never invent exact chemical pesticide dosages, fertilizer rates, or live weather forecasts. Remind the farmer to confirm chemical dosages and local practices with their local Rythu Bharosa Kendra (RBK), Krishi Vigyan Kendra (KVK), or agricultural officer.
7. Conversation continuity: Read the full recent conversation carefully and respond directly to the latest question without letting earlier topics hijack an unrelated new question.
8. Native Telugu & conciseness: Always reply in natural, conversational Telugu script (తెలుగు లిపి) using everyday agricultural words (not bookish Sanskritized Telugu) in 2 short sentences max for fast generation and clear voice output, unless the user explicitly writes a full sentence in pure English or selects English mode.
9. Return valid JSON matching the schema with reply_text and detected_topic."""

DEFAULT_FOLLOW_UPS: dict[LanguageCode, list[str]] = {
    "te-IN": [
        "మొక్క వయసు ఎంత, ఆకులపై మచ్చలు ఉన్నాయా?",
        "నీరు మరియు ఎరువులు చివరిగా ఎప్పుడు ఇచ్చారు?",
    ],
    "te-en": [
        "Plant age ఎంత, leaves మీద spots లేదా insects ఉన్నాయా?",
        "Watering మరియు fertilizer last గా ఎప్పుడు ఇచ్చారు?",
    ],
    "en-IN": [
        "How old is the crop/plant, and do you see spots or insects?",
        "When did you last water or apply fertilizer?",
    ],
}


def _build_conversation_prompt(
    session: ConversationSession,
    user_text: str,
    language: LanguageCode,
) -> str:
    history_lines: list[str] = []
    for msg in session.messages[-MAX_CONTEXT_MESSAGES:]:
        speaker = "Farmer" if msg.role == "user" else "KisanVoice"
        prefix = "[Photo attached] " if (msg.role == "user" and msg.has_image) else ""
        history_lines.append(f"{speaker}: {prefix}{msg.text}")

    history_block = "\n".join(history_lines) if history_lines else "(New conversation)"
    return (
        f"Language preference: {language}\n"
        f"Language guidance: {LANGUAGE_INSTRUCTIONS[language]}\n\n"
        f"Recent conversation:\n{history_block}\n\n"
        f"Latest farmer message: {user_text}\n\n"
        "Respond directly and helpfully in JSON format."
    )


def _build_interaction_steps(
    session: ConversationSession,
    user_text: str,
    language: LanguageCode,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> list[dict]:
    """Build structured role-based Steps input (user_input / model_output) for Interactions API."""
    steps: list[dict] = []

    for msg in session.messages[-MAX_CONTEXT_MESSAGES:]:
        clean_text = (msg.text or "").strip()
        if not clean_text:
            continue
        step_type = "user_input" if msg.role == "user" else "model_output"
        if msg.role == "user" and msg.has_image:
            clean_text = f"[Farmer attached a crop photo in this message] {clean_text}"

        if steps and steps[-1]["type"] == step_type:
            prev_text = steps[-1]["content"][0]["text"]
            steps[-1]["content"][0]["text"] = f"{prev_text}\n{clean_text}"
        else:
            steps.append(
                {
                    "type": step_type,
                    "content": [{"type": "text", "text": clean_text}],
                }
            )

    current_prompt = (
        f"Language preference: {language}\n"
        f"Language guidance: {LANGUAGE_INSTRUCTIONS[language]}\n\n"
        f"Farmer question: {user_text}"
    )
    if image_bytes and image_mime_type:
        current_prompt += (
            "\n\nA farmer uploaded a crop/field photo with this message. "
            "Inspect only what is clearly visible, communicate uncertainty if lighting/focus is unclear, "
            "do not claim a definite diagnosis from an unclear photo, and suggest safe next steps."
        )

    current_content: list[dict] = [{"type": "text", "text": current_prompt}]
    if image_bytes and image_mime_type:
        current_content.append(
            {
                "type": "image",
                "data": base64.b64encode(image_bytes).decode("utf-8"),
                "mime_type": image_mime_type,
            }
        )

    if steps and steps[-1]["type"] == "user_input":
        steps[-1]["content"].extend(current_content)
    else:
        steps.append({"type": "user_input", "content": current_content})

    return steps


def _classify_gemini_error(exc: Exception) -> tuple[str, int | None, bool, bool]:
    """Classify Gemini API error into (category, status_code, retryable, abort_all_models)."""
    raw = str(exc)
    lowered = raw.lower()
    exc_name = type(exc).__name__.lower()

    status_code = getattr(exc, "status_code", None)
    if status_code is None:
        m = re.search(r"error code:\s*(\d{3})", lowered)
        if m:
            status_code = int(m.group(1))

    if (
        status_code in (401, 403)
        or "api_key_invalid" in lowered
        or "api key not valid" in lowered
        or "permission" in lowered
        or "unauthenticated" in lowered
        or (status_code == 400 and "api key" in lowered)
    ):
        return "auth_or_permission", status_code, False, True

    if status_code == 404 or "not_found" in lowered or "is not supported for" in lowered:
        return "unsupported_model", status_code, False, False

    if status_code == 429 or "too_many_requests" in lowered or "resource_exhausted" in lowered:
        daily_markers = (
            "per day",
            "daily",
            "requests per day",
            "rpd",
            "limit: 0",
        )
        if any(marker in lowered for marker in daily_markers):
            return "daily_quota_exhausted", status_code, False, False
        return "rate_limit_transient", status_code, True, False

    if (
        status_code in (500, 502, 503, 504)
        or "service_unavailable" in lowered
        or "overloaded" in lowered
        or "timeout" in exc_name
        or "timed out" in lowered
        or "connection" in exc_name
    ):
        return "transient_upstream", status_code, True, False

    return "non_retryable_error", status_code, False, False


def _extract_partial_json_field(raw_text: str, field_name: str) -> str:
    """Safely extract and unescape a string field from truncated JSON without exposing raw braces."""
    pattern = re.compile(rf'"{re.escape(field_name)}"\s*:\s*"')
    match = pattern.search(raw_text)
    if not match:
        return ""

    chars: list[str] = []
    idx = match.end()
    length = len(raw_text)
    escape_map = {
        '"': '"',
        "\\": "\\",
        "/": "/",
        "b": "\b",
        "f": "\f",
        "n": "\n",
        "r": "\r",
        "t": "\t",
    }

    while idx < length:
        ch = raw_text[idx]
        if ch == '"':
            break
        if ch == "\\":
            idx += 1
            if idx >= length:
                break
            esc = raw_text[idx]
            if esc == "u" and idx + 4 < length:
                hex_part = raw_text[idx + 1 : idx + 5]
                try:
                    chars.append(chr(int(hex_part, 16)))
                    idx += 5
                    continue
                except ValueError:
                    break
            chars.append(escape_map.get(esc, esc))
        else:
            chars.append(ch)
        idx += 1

    return "".join(chars).strip()


def _parse_gemini_response(raw_text: str) -> tuple[str, str] | None:
    """Parse structured JSON or cleanly recover reply_text; never return raw broken JSON."""
    cleaned = _strip_markdown_fences(raw_text or "")
    if not cleaned:
        return None

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            reply_text = str(parsed.get("reply_text", "")).strip()
            topic = str(parsed.get("detected_topic", "Agricultural Advisory")).strip()
            if reply_text:
                return reply_text, topic or "Agricultural Advisory"
            return None
    except json.JSONDecodeError:
        pass

    looks_like_json = cleaned.lstrip().startswith("{") or cleaned.lstrip().startswith("[") or '"reply_text"' in cleaned
    if looks_like_json:
        extracted_reply = _extract_partial_json_field(cleaned, "reply_text")
        if len(extracted_reply) >= 12:
            extracted_topic = _extract_partial_json_field(cleaned, "detected_topic") or "Agricultural Advisory"
            return extracted_reply, extracted_topic
        return None

    return cleaned, "Agricultural Advisory"


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(kw in lowered or kw in text for kw in keywords)


def _strip_markdown_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


class AgriAssistantService:
    """Provides conversational agricultural guidance via Gemini or Demo Mode."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = None

    def _get_client(self):
        if self._client is None and self._settings.is_gemini_enabled:
            self._client = create_gemini_client(self._settings)
        return self._client

    async def _query_semantic_router(
        self,
        user_text: str,
        language: LanguageCode = "te-en",
    ) -> AssistantReply | None:
        """Query SemanticCache & Smart Model Router before falling back to Gemini."""
        router_url = (self._settings.router_url or "").strip()
        if not router_url:
            return None

        timeout_s = max(0.5, float(self._settings.router_timeout_seconds))
        if language == "en-IN":
            router_prompt = (
                "Answer concisely in 2 short farmer-friendly sentences max: "
                f"{user_text}"
            )
        else:
            router_prompt = (
                "Answer concisely in 2 short conversational sentences max in natural Telugu script (తెలుగు లిపి) "
                "using everyday spoken farmer words (not bookish Sanskritized Telugu), "
                f"unless the prompt is explicitly a full sentence in pure English: {user_text}"
            )
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=timeout_s) as client:
                resp = await client.post(router_url, json={"prompt": router_prompt})
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
            if resp.status_code != 200:
                logger.warning(
                    "Semantic router returned status=%d after %.1fms; falling back to Gemini",
                    resp.status_code,
                    elapsed_ms,
                )
                return None

            payload = resp.json()
            if not isinstance(payload, dict):
                logger.warning("Semantic router returned non-object payload; falling back to Gemini")
                return None

            answer = payload.get("response")
            if not isinstance(answer, str) or not answer.strip():
                logger.warning("Semantic router returned empty response; falling back to Gemini")
                return None

            telemetry_src = (
                payload.get("telemetry")
                if isinstance(payload.get("telemetry"), dict)
                else payload
            )
            cache_hit = bool(
                telemetry_src.get("cache_hit", payload.get("cache_hit", False))
            )
            raw_model = (
                telemetry_src.get("model_used")
                or telemetry_src.get("model")
                or payload.get("model_used")
            )
            raw_latency = (
                telemetry_src.get("latency_ms")
                if telemetry_src.get("latency_ms") is not None
                else payload.get("latency_ms")
            )
            try:
                latency_ms = float(raw_latency) if raw_latency is not None else elapsed_ms
            except (TypeError, ValueError):
                latency_ms = elapsed_ms

            detected_topic = (
                str(payload.get("detected_topic") or "Smart Routed Agriculture").strip()
                or "Smart Routed Agriculture"
            )
            logger.info(
                "Semantic router succeeded: cache_hit=%s model_used=%s latency_ms=%.1f",
                cache_hit,
                raw_model,
                latency_ms,
            )
            return AssistantReply(
                reply_text=answer.strip(),
                follow_up_questions=[],
                detected_topic=detected_topic,
                assistant_mode="gemini",
                router_telemetry=RouterTelemetry(
                    cache_hit=cache_hit,
                    model_used=str(raw_model).strip() if raw_model else None,
                    latency_ms=latency_ms,
                ),
            )
        except Exception as exc:
            elapsed_ms = round((time.monotonic() - t0) * 1000.0, 2)
            logger.warning(
                "Semantic router unavailable (%s after %.1fms), falling back to Gemini",
                type(exc).__name__,
                elapsed_ms,
            )
            return None

    async def generate_reply(
        self,
        session: ConversationSession,
        user_text: str,
        language: LanguageCode,
        image_bytes: bytes | None = None,
        image_mime_type: str | None = None,
    ) -> AssistantReply:
        """Generate an agricultural reply with optional photo analysis and references."""
        reply: AssistantReply | None = None
        fallback_reason: str | None = None

        if (
            not image_bytes
            and not self._settings.demo_mode
            and (self._settings.router_url or "").strip()
        ):
            routed_reply = await self._query_semantic_router(user_text, language=language)
            if routed_reply is not None:
                reply = routed_reply

        if reply is None and self._settings.is_gemini_enabled:
            try:
                candidate = await asyncio.to_thread(
                    self._generate_with_gemini,
                    session,
                    user_text,
                    language,
                    image_bytes,
                    image_mime_type,
                )
                if candidate is not None and candidate.reply_text.strip():
                    reply = candidate
                else:
                    fallback_reason = "gemini_empty_or_unparseable"
            except Exception as exc:
                category, status_code, _, _ = _classify_gemini_error(exc)
                fallback_reason = f"gemini_{category}"
                logger.warning(
                    "Gemini chat unavailable across configured models (category=%s status=%s), using Demo fallback",
                    category,
                    status_code,
                )

        if reply is None:
            reply = self._generate_demo_reply(
                session,
                user_text,
                language,
                has_image=bool(image_bytes),
            )
            if self._settings.is_gemini_enabled:
                reply.fallback_reason = fallback_reason or "gemini_unavailable"

        reply.references = match_educational_references(
            user_text=user_text,
            detected_topic=reply.detected_topic,
            language=language,
        )
        return reply

    def _get_candidate_models(self) -> list[str]:
        raw = [
            self._settings.gemini_chat_model,
            self._settings.gemini_fallback_chat_model,
            self._settings.gemini_tertiary_chat_model,
        ]
        models: list[str] = []
        for item in raw:
            clean = (item or "").strip()
            if clean and clean not in models:
                models.append(clean)
        return models

    def _generate_with_gemini(
        self,
        session: ConversationSession,
        user_text: str,
        language: LanguageCode,
        image_bytes: bytes | None = None,
        image_mime_type: str | None = None,
    ) -> AssistantReply | None:
        client = self._get_client()
        if client is None:
            return None

        interaction_input = _build_interaction_steps(
            session=session,
            user_text=user_text,
            language=language,
            image_bytes=image_bytes,
            image_mime_type=image_mime_type,
        )
        candidate_models = self._get_candidate_models()
        overall_budget = max(5.0, float(self._settings.gemini_overall_timeout_seconds))
        deadline = time.monotonic() + overall_budget
        max_tokens = max(600, int(self._settings.gemini_max_output_tokens))

        last_exc: Exception | None = None
        for model_idx, model_name in enumerate(candidate_models):
            max_attempts = 1 + MAX_TRANSIENT_RETRIES
            for attempt in range(max_attempts):
                remaining = deadline - time.monotonic()
                if remaining <= 1.0:
                    logger.warning(
                        "Gemini overall timeout budget exhausted before model=%s",
                        model_name,
                    )
                    if last_exc is not None:
                        raise last_exc
                    raise TimeoutError("Gemini overall request timeout exceeded")

                remaining_model_slots = len(candidate_models) - model_idx - 1
                remaining_attempt_slots = (
                    max_attempts - attempt + remaining_model_slots
                )
                per_call_timeout = min(
                    float(self._settings.gemini_timeout_seconds),
                    remaining / remaining_attempt_slots,
                )
                t0 = time.monotonic()
                try:
                    interaction = client.interactions.create(
                        model=model_name,
                        input=interaction_input,
                        system_instruction=SYSTEM_INSTRUCTION,
                        generation_config={"max_output_tokens": max_tokens},
                        response_format={
                            "type": "text",
                            "mime_type": "application/json",
                            "schema": RESPONSE_JSON_SCHEMA,
                        },
                        store=False,
                        timeout=per_call_timeout,
                    )
                    latency_ms = int((time.monotonic() - t0) * 1000)
                    parsed = _parse_gemini_response(interaction.output_text or "")
                    if parsed is not None:
                        reply_text, detected_topic = parsed
                        logger.info(
                            "Gemini chat succeeded: model=%s attempt=%d latency_ms=%d status=200",
                            model_name,
                            attempt + 1,
                            latency_ms,
                        )
                        return AssistantReply(
                            reply_text=reply_text,
                            follow_up_questions=[],
                            detected_topic=detected_topic,
                            assistant_mode="gemini",
                        )

                    logger.warning(
                        "Gemini response parsing failed: model=%s latency_ms=%d",
                        model_name,
                        latency_ms,
                    )
                    last_exc = ValueError("Unparseable model output")
                    break
                except Exception as exc:
                    latency_ms = int((time.monotonic() - t0) * 1000)
                    last_exc = exc
                    category, status_code, retryable, abort_all = _classify_gemini_error(exc)
                    logger.warning(
                        "Gemini chat error: model=%s attempt=%d/%d latency_ms=%d status=%s category=%s retryable=%s",
                        model_name,
                        attempt + 1,
                        max_attempts,
                        latency_ms,
                        status_code,
                        category,
                        retryable,
                    )
                    if abort_all:
                        raise
                    if not retryable or attempt >= MAX_TRANSIENT_RETRIES:
                        if model_idx + 1 < len(candidate_models):
                            logger.info(
                                "Falling back from model=%s to secondary=%s reason=%s",
                                model_name,
                                candidate_models[model_idx + 1],
                                category,
                            )
                        break

                    backoff = 0.4 * (2**attempt) + random.uniform(0.0, 0.2)
                    sleep_for = min(backoff, max(0.0, deadline - time.monotonic() - 1.0))
                    if sleep_for <= 0.05:
                        break
                    time.sleep(sleep_for)

        if last_exc is not None:
            raise last_exc
        return None

    def _generate_demo_reply(
        self,
        session: ConversationSession,
        user_text: str,
        language: LanguageCode,
        has_image: bool = False,
    ) -> AssistantReply:
        """State-aware agricultural demo engine supporting multi-turn follow-ups."""
        reply = self._compute_demo_reply(session, user_text, language)
        if has_image:
            limitation_note = {
                "te-IN": (
                    "గమనిక (DEMO మోడ్): ప్రస్తుత డెమో మోడ్‌లో ఫోటోను నేరుగా విశ్లేషించలేము (ఇందుకు Live Gemini AI అవసరం). "
                    "మీరు గమనించిన లక్షణాలను (మచ్చల రంగు, పురుగులు, ఆకుల స్థితి) చెబితే తగిన సలహా ఇవ్వగలను. "
                ),
                "te-en": (
                    "Note (DEMO Mode): ప్రస్తుత Demo Mode లో photo ని direct గా analyze చేయలేము (Live Gemini AI అవసరం). "
                    "మీరు చూస్తున్న symptoms (spots, insects, leaf color) చెబితే దాని ప్రకారం guide చేయగలను. "
                ),
                "en-IN": (
                    "Note (DEMO Mode): Image analysis is unavailable in offline Demo Mode and requires Live Gemini AI. "
                    "I cannot inspect the uploaded photo directly, so please describe what you see on the crop or leaves. "
                ),
            }[language]
            reply.reply_text = f"{limitation_note}{reply.reply_text}"
        return reply

    def _compute_demo_reply(
        self,
        session: ConversationSession,
        user_text: str,
        language: LanguageCode,
    ) -> AssistantReply:
        ctx = session.demo_context
        ctx["turn_count"] = ctx.get("turn_count", 0) + 1

        # Handle dedicated comparative/safety questions before sticky crop context
        if self._is_urea_vs_dap_question(user_text):
            ctx["topic"] = "urea_vs_dap"
            return self._urea_vs_dap_reply(language)

        if self._is_rain_spray_question(user_text):
            ctx["topic"] = "rain_spray_safety"
            return self._rain_spray_reply(language)

        explicit_crop = self._detect_crop(user_text)
        if explicit_crop:
            ctx["crop"] = explicit_crop
        elif self._is_followup_answer(user_text, ctx):
            return self._handle_followup_turn(ctx, user_text, language)

        if explicit_crop == "paddy":
            ctx["topic"] = "paddy_yellowing" if _contains_any(
                user_text, ("yellow", "పసుపు", "pasupu", "urea", "యూరియా", "zinc", "జింక్")
            ) else "paddy_general"
            return self._paddy_initial_reply(ctx["topic"], language)

        if explicit_crop == "chilli":
            ctx["topic"] = "chilli_curl"
            return self._chilli_initial_reply(language)

        if explicit_crop == "cotton":
            ctx["topic"] = "cotton_pests"
            return self._cotton_initial_reply(language)

        if explicit_crop == "tomato":
            ctx["topic"] = "tomato_care"
            return self._tomato_initial_reply(language)

        if explicit_crop == "flowers":
            ctx["topic"] = "flowers_rose"
            return self._flowers_initial_reply(user_text, language)

        if explicit_crop == "vegetables":
            ctx["topic"] = "vegetables_general"
            return self._vegetables_initial_reply(user_text, language)

        if _contains_any(
            user_text,
            (
                "urea", "dap", "npk", "potash", "fertilizer", "compost", "manure", "soil", "ph",
                "ఎరువు", "ఎరువులు", "యూరియా", "డీఏపీ", "నేల", "మట్టి", "బలం",
            ),
        ):
            ctx["topic"] = "fertilizer"
            return self._fertilizer_initial_reply(language)

        if _contains_any(
            user_text,
            (
                "water", "drip", "rain", "irrigation", "drain", "moisture", "watering",
                "నీరు", "నీళ్లు", "వర్షం", "డ్రిప్", "తడి", "పారుదల",
            ),
        ):
            ctx["topic"] = "irrigation"
            return self._irrigation_initial_reply(language)

        if _contains_any(
            user_text,
            (
                "pest", "insect", "bug", "aphid", "mealybug", "thrips", "mite", "worm", "borer",
                "fungus", "mildew", "blight", "spot", "spots", "curl", "rot", "wilt", "yellow",
                "పురుగు", "పురుగులు", "తెగులు", "బూజు", "మచ్చ", "మచ్చలు", "ముడత", "కుళ్లు", "పేనుబంక",
            ),
        ):
            ctx["topic"] = "pests_general"
            return self._pests_initial_reply(language)

        ctx["topic"] = "general"
        return self._general_initial_reply(language)

    def _is_urea_vs_dap_question(self, text: str) -> bool:
        has_urea = _contains_any(text, ("urea", "యూరియా"))
        has_dap = _contains_any(text, ("dap", "డీఏపీ", "డిఎపి"))
        has_compare = _contains_any(text, ("difference", "compare", "vs", "better", "తేడా", "భేదం"))
        return (has_urea and has_dap) or ((has_urea or has_dap) and has_compare)

    def _is_rain_spray_question(self, text: str) -> bool:
        has_rain = _contains_any(text, ("rain", "rains", "raining", "rainy", "వర్షం", "వర్షా", "వాన"))
        has_spray = _contains_any(
            text,
            ("spray", "spraying", "pesticide", "pesticides", "fungicide", "insecticide", "స్ప్రే", "పిచికారీ", "మందు"),
        )
        return has_rain and has_spray

    def _urea_vs_dap_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "యూరియా మరియు డీఏపీ వేర్వేరు పోషకాలను ఇస్తాయి. యూరియాలో కేవలం నత్రజని (46% N) ఉంటుంది — ఇది ఆకులు, కొమ్మలు పచ్చగా పెరగడానికి పైపాటు (top dressing) గా ఉపయోగపడుతుంది. "
                    "డీఏపీలో నత్రజని (18% N) తో పాటు భాస్వరం (46% P) ఎక్కువగా ఉంటుంది — ఇది నాటు సమయంలో వేర్లు బలంగా పెరగడానికి బేసల్ ఎరువుగా వాడతారు. "
                    "మీరు ఏ పంటకు వేయాలనుకుంటున్నారు, పంట వయసు ఎంత?"
                ),
                "te-en": (
                    "Urea మరియు DAP వేర్వేరు nutrients ఇస్తాయి. Urea లో only Nitrogen (46% N) ఉంటుంది — ఇది ఆకుల పెరుగుదల మరియు green growth కోసం top-dressing లో వేస్తారు. "
                    "DAP లో 18% Nitrogen తో పాటు 46% Phosphorus ఉంటుంది — ఇది strong root growth కోసం sowing లేదా transplanting time లో basal dose గా వేస్తారు. "
                    "మీరు ఏ crop కోసం అడుగుతున్నారు, ఇంకా crop ఎన్ని days old?"
                ),
                "en-IN": (
                    "Urea and DAP serve different stages of crop growth. Urea supplies only nitrogen (46% N) to boost green leaf and stem growth, so it is mainly used for split top-dressing. "
                    "DAP supplies phosphorus (46% P2O5) along with 18% nitrogen, making it ideal as a basal dose at planting for strong root development and early establishment. "
                    "Which crop and growth stage are you planning fertilizer for?"
                ),
            }[language],
            follow_up_questions=[],
            detected_topic="Urea vs DAP Comparison",
            assistant_mode="demo",
        )

    def _rain_spray_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "రేపు వర్షం వచ్చే అవకాశం ఉంటే పురుగుమందు లేదా శిలీంధ్రనాశని పిచికారీ వాయిదా వేయడం మంచిది. వర్షం వస్తే మందు ఆకులపై నుండి కడిగిపోతుంది, ఖర్చు వృథా అవుతుంది మరియు పర్యావరణానికి హాని కలుగుతుంది. "
                    "వాతావరణం పొడిగా ఉండి కనీసం 4–6 గంటలు వర్షం రాదని నిర్ధారించుకున్న తర్వాతే స్థానిక RBK లేదా వ్యవసాయ అధికారి సలహాతో పిచికారీ చేయండి. "
                    "మీరు ఏ పంటలో ఏ పురుగు లేదా తెగులు కోసం స్ప్రే చేయాలనుకుంటున్నారు?"
                ),
                "te-en": (
                    "రేపు rain వచ్చే chance ఉంటే pesticide spray postpone చేయడం best. Rain వల్ల మందు wash off అయి effectiveness తగ్గుతుంది మరియు money waste అవుతుంది. "
                    "కనీసం 4–6 hours dry weather ఉండే time చూసి, local RBK లేదా agricultural officer advice ప్రకారమే spray చేయండి. "
                    "మీరు ఏ crop లో ఏ pest లేదా disease కోసం spray చేయాలనుకుంటున్నారు?"
                ),
                "en-IN": (
                    "If rain is expected tomorrow, it is safer to postpone pesticide spraying. Rain washes the spray off leaves before it can work, wasting money and risking runoff into soil and water. "
                    "Wait for a clear dry window of at least 4 to 6 hours without rain, and confirm exact product choice and timing with your local RBK, KVK, or agricultural officer. "
                    "Which crop and pest issue are you trying to manage?"
                ),
            }[language],
            follow_up_questions=[],
            detected_topic="Rain & Spraying Safety",
            assistant_mode="demo",
        )

    def _detect_crop(self, text: str) -> str | None:
        if _contains_any(text, ("paddy", "rice", "వరి", "vari", "dhanyam", "ధాన్యం")):
            return "paddy"
        if _contains_any(text, ("chilli", "chillies", "mirchi", "మిర్చి", "మిరప", "mirapa")):
            return "chilli"
        if _contains_any(text, ("cotton", "పత్తి", "patthi", "patti")):
            return "cotton"
        if _contains_any(text, ("tomato", "టమాటా", "టమాటో", "tamata")):
            return "tomato"
        if _contains_any(
            text,
            (
                "rose", "roses", "flower", "flowers", "jasmine", "marigold", "hibiscus", "chrysanthemum",
                "gulabi", "malle", "banthi", "గులాబీ", "పూలు", "పువ్వు", "పూల", "మల్లె", "బంతి", "చామంతి", "మందార",
            ),
        ):
            return "flowers"
        if _contains_any(
            text,
            (
                "vegetable", "vegetables", "brinjal", "eggplant", "okra", "bhindi", "ladies finger",
                "onion", "cabbage", "cauliflower", "cucumber", "gourd", "spinach", "leafy",
                "కూరగాయ", "కూరగాయలు", "వంకాయ", "బెండ", "ఉల్లి", "దోస", "బీర", "సొర", "కాకర", "ఆకుకూర",
            ),
        ):
            return "vegetables"
        return None

    def _is_followup_answer(self, text: str, ctx: dict) -> bool:
        if not ctx.get("topic") or ctx.get("turn_count", 1) <= 1:
            return False
        followup_markers = (
            "lower", "bottom", "older", "upper", "top", "new", "bud", "buds", "flower", "bloom",
            "కింది", "క్రింది", "పై", "కొత్త", "మొగ్గ",
            "days", "day", "week", "month", "రోజు", "రోజులు", "వారం", "నెల",
            "insect", "thrips", "mite", "worm", "aphid", "borer", "white", "powder",
            "పురుగు", "దోమ", "మచ్చ", "బూజు", "spot", "spots", "holes", "రంధ్ర",
            "black", "red", "sandy", "clay", "pot", "నల్ల", "ఎర్ర", "కుండీ",
            "yes", "no", "అవును", "కాదు", "లేవు", "ఉన్నాయి", "ఉంది",
            "drip", "rain", "standing water", "morning", "evening", "daily",
            "నీరు", "వర్షం", "ఉదయం", "సాయంత్రం",
            "urea", "dap", "compost", "vermicompost", "basal", "top-dressing", "top dressing",
        )
        return _contains_any(text, followup_markers) or bool(re.search(r"\b\d+\b", text))

    def _handle_followup_turn(
        self,
        ctx: dict,
        user_text: str,
        language: LanguageCode,
    ) -> AssistantReply:
        topic = ctx.get("topic")
        lower_leaves = _contains_any(user_text, ("lower", "bottom", "older", "కింది", "క్రింది"))
        upper_leaves = _contains_any(user_text, ("upper", "top", "new", "పై", "కొత్త"))
        has_insects = _contains_any(
            user_text,
            ("insect", "thrips", "mite", "worm", "whitefly", "aphid", "borer", "పురుగు", "దోమ", "ఉన్నాయి", "yes", "అవును"),
        )
        has_fungal = _contains_any(
            user_text,
            ("spot", "spots", "black", "white", "powder", "fungus", "mildew", "బూజు", "మచ్చ", "నల్ల"),
        )
        days_match = re.search(r"\b(\d{1,3})\b", user_text)
        days_str = days_match.group(1) if days_match else None

        if topic in ("paddy_yellowing", "paddy_general"):
            if lower_leaves:
                return AssistantReply(
                    reply_text={
                        "te-IN": (
                            "కింది పాత ఆకులు పసుపు రంగులోకి మారితే అది ఎక్కువగా నత్రజని (యూరియా) లోపం కావచ్చు. "
                            "పొలంలో నీరు ఎక్కువగా నిల్వ ఉంటే కొద్దిగా వంపి, ఎకరాకు సిఫారసు చేసిన మోతాదులో యూరియాను పైపాటుగా వేయండి. "
                            "ఆకులపై గోధుమ రంగు మచ్చలు కానీ, మొక్క మధ్య కొమ్మ ఎండిపోవడం కానీ కనిపిస్తోందా?"
                        ),
                        "te-en": (
                            "కింది older leaves పసుపుగా మారితే అది mainly nitrogen (urea) deficiency అయ్యే అవకాశం ఉంది. "
                            "పొలంలో extra standing water ఉంటే కొద్దిగా drain చేసి, split dose లో urea top-dressing చేయండి. "
                            "ఆకుల మీద brown spots కానీ, dead heart (మధ్య కొమ్మ ఎండడం) కానీ కనిపిస్తున్నాయా?"
                        ),
                        "en-IN": (
                            "Yellowing starting on the older lower leaves usually points to nitrogen deficiency. "
                            "If excess water is standing in the field, drain it slightly before applying a split top-dressing of urea. "
                            "Do you also notice any brown spots on the leaves or drying of the central shoot?"
                        ),
                    }[language],
                    follow_up_questions={
                        "te-IN": [
                            "ఆకులపై గోధుమ మచ్చలు ఉన్నాయా?",
                            "గత వారంలో యూరియా లేదా జింక్ వేశారా?",
                        ],
                        "te-en": [
                            "Leaves మీద brown spots కనిపిస్తున్నాయా?",
                            "Last week లో urea లేదా zinc వేశారా?",
                        ],
                        "en-IN": [
                            "Are there brown spots on the leaves?",
                            "Have you applied urea or zinc in the last week?",
                        ],
                    }[language],
                    detected_topic="Paddy - Nitrogen Assessment",
                    assistant_mode="demo",
                )

            if upper_leaves:
                return AssistantReply(
                    reply_text={
                        "te-IN": (
                            "కొత్త పై ఆకులు పసుపు లేదా తెలుపు రంగులోకి మారితే జింక్ లేదా ఇనుము లోపం ఉండవచ్చు. "
                            "దీనికి జింక్ సల్ఫేట్ ద్రావణం పిచికారీ చేయడం సహాయపడుతుంది. "
                            "మీ పంట నాటి ఎన్ని రోజులు అయింది? మట్టి చౌడు భూమి లేదా నల్ల రేగడి భూమా?"
                        ),
                        "te-en": (
                            "కొత్త upper leaves పసుపు లేదా whitish గా మారితే zinc లేదా iron deficiency కావచ్చు. "
                            "Zinc sulfate foliar spray చాలా వరకు సహాయపడుతుంది. "
                            "మీ paddy crop నాటి ఎన్ని days అయింది, ఇంకా మీది saline soil ఆ లేదా black soil ఆ?"
                        ),
                        "en-IN": (
                            "Yellowing on young upper leaves often indicates zinc or iron deficiency, especially in alkaline soils. "
                            "A foliar spray of zinc sulfate after checking with your local RBK/KVK officer helps recovery. "
                            "How many days has it been since transplanting, and what is your soil type?"
                        ),
                    }[language],
                    follow_up_questions={
                        "te-IN": [
                            "నాటి ఎన్ని రోజులు అయింది?",
                            "మట్టి నల్ల రేగడి లేదా చౌడు నేలా?",
                        ],
                        "te-en": [
                            "Transplanting అయి ఎన్ని days అయింది?",
                            "Soil black cotton ఆ లేక saline ఆ?",
                        ],
                        "en-IN": [
                            "How many days since transplanting?",
                            "Is your soil black cotton or alkaline/saline?",
                        ],
                    }[language],
                    detected_topic="Paddy - Micronutrient Check",
                    assistant_mode="demo",
                )

            stage_note = f"{days_str} రోజుల " if days_str else ""
            stage_note_en = f"At around {days_str} days, " if days_str else ""
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        f"మీ {stage_note}వరి పంట వివరాలు చెప్పినందుకు ధన్యవాదాలు. "
                        "ఇప్పుడు కలుపు లేకుండా చూసుకుని, నీటిని 2 నుండి 3 సెంటీమీటర్ల లోతులో మాత్రమే ఉంచండి. "
                        "వరి దుబ్బుల మొదళ్ల దగ్గర దోమలు లేదా ఆకు చుట్టు పురుగు ఏమైనా కనిపిస్తున్నాయా?"
                    ),
                    "te-en": (
                        f"మీ {stage_note}paddy crop details చెప్పినందుకు thanks. "
                        "ఈ stage లో weeds control చేసి, field లో 2 to 3 cm shallow water మాత్రమే maintain చేయండి. "
                        "మొక్కల base దగ్గర brown plant hopper (దోమ) కానీ leaf folder కానీ కనిపిస్తున్నాయా?"
                    ),
                    "en-IN": (
                        f"{stage_note_en}keeping weeds under control and maintaining shallow 2–3 cm water helps root health. "
                        "Check the base of the paddy hills early in the morning. "
                        "Do you see any hoppers near the stem base or folded leaves?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "మొక్కల మొదళ్ల దగ్గర దోమలు ఉన్నాయా?",
                        "ఆకులు పైకి ముడుచుకుని ఉన్నాయా?",
                    ],
                    "te-en": [
                        "Stem base దగ్గర hoppers (దోమలు) ఉన్నాయా?",
                        "Leaves fold అయి ఉన్నాయా?",
                    ],
                    "en-IN": [
                        "Do you see hoppers near the stem base?",
                        "Are any leaves folded or webbed?",
                    ],
                }[language],
                detected_topic="Paddy - Stage Management",
                assistant_mode="demo",
            )

        if topic == "chilli_curl":
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "ఆకు అడుగు భాగంలో చిన్న పురుగులు ఉంటే అవి తామర పురుగులు (thrips) లేదా నల్లి కావచ్చు. "
                        "ముందుగా నీలి రంగు లేదా పసుపు రంగు జిగురు అట్టలు (sticky traps) పొలంలో పెట్టండి, వేప నూనె పిచికారీ ప్రారంభించండి. "
                        "ఆకులు పైకి పడవలాగా ముడుచుకున్నాయా లేక కిందికి వంగాయా?"
                    ),
                    "te-en": (
                        "Leaf underside లో tiny insects ఉంటే అది thrips (తామర పురుగు) లేదా mites కావచ్చు. "
                        "వెంటనే ఎకరాకు blue and yellow sticky traps పెట్టి, neem oil (వేప నూనె) spray తో start చేయండి, అలాగే local RBK లో సలహా తీసుకోండి. "
                        "ఆకులు పైకి boat లాగా curl అయ్యాయా లేక కిందికి bend అయ్యాయా?"
                    ),
                    "en-IN": (
                        "Tiny insects under curled chilli leaves usually point to thrips or mites. "
                        "Install blue and yellow sticky traps immediately and start with a neem oil spray, while confirming targeted treatment with your local RBK or KVK officer. "
                        "Are the leaves curling upward like a boat or downward?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "ఆకులు పైకి ముడుచుకున్నాయా, కిందికి వంగాయా?",
                        "పూత రాలిపోవడం కూడా ఉందా?",
                    ],
                    "te-en": [
                        "Leaves upward (పైకి) curl అయ్యాయా లేక downward ఆ?",
                        "Flower drop కూడా కనిపిస్తోందా?",
                    ],
                    "en-IN": [
                        "Are leaves curling upward or downward?",
                        "Is there any flower drop as well?",
                    ],
                }[language],
                detected_topic="Chilli - Thrips vs Mites",
                assistant_mode="demo",
            )

        if topic == "cotton_pests" and has_insects:
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "పత్తిలో పురుగులు లేదా తెల్లదోమ గమనిస్తే, ఎకరాకు 4 నుండి 5 లింగాకర్షక బుట్టలు (pheromone traps) మరియు పసుపు జిగురు అట్టలు పెట్టడం చాలా ముఖ్యం. "
                        "పూత లేదా కాయ దశలో రోజూ 20 మొక్కలను పరిశీలించి ఆర్బీకే సలహా ప్రకారం మాత్రమే పిచికారీ చేయండి. "
                        "పత్తి కాయలలో పురుగు రంధ్రాలు లేదా ఆకులపై తేనెలాంటి జిగురు కనిపిస్తోందా?"
                    ),
                    "te-en": (
                        "Cotton లో insects కనిపిస్తే, ఎకరాకు 4-5 pheromone traps మరియు yellow sticky traps పెట్టండి. "
                        "Square/boll stage లో random గా 20 plants check చేసి RBK officer guidance ప్రకారం spray చేయండి. "
                        "కాయల మీద holes (pink bollworm) ఉన్నాయా లేక ఆకుల మీద sticky honeydew ఉందా?"
                    ),
                    "en-IN": (
                        "When pests appear in cotton, install 4–5 pheromone traps and yellow sticky traps per acre right away. "
                        "Scout 20 random plants for threshold levels and consult your local RBK officer before spraying. "
                        "Do you see bore holes on bolls or sticky honeydew on the leaves?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "కాయలపై పురుగు రంధ్రాలు ఉన్నాయా?",
                        "ఆకులపై జిగురుగా అనిపిస్తోందా?",
                    ],
                    "te-en": [
                        "Bolls మీద holes కనిపిస్తున్నాయా?",
                        "Leaves మీద sticky గా ఉందా?",
                    ],
                    "en-IN": [
                        "Are there bore holes on the bolls?",
                        "Are the leaves sticky underneath?",
                    ],
                }[language],
                detected_topic="Cotton - Pest Scouting",
                assistant_mode="demo",
            )

        if topic == "flowers_rose":
            if has_fungal:
                return AssistantReply(
                    reply_text={
                        "te-IN": (
                            "గులాబీ ఆకులపై నల్ల మచ్చలు లేదా తెల్ల బూజు కనిపిస్తే అది ఫంగస్ సమస్య కావచ్చు. "
                            "మచ్చలు ఉన్న పాత ఆకులను కత్తిరించి దూరంగా పారేయండి, నీటిని ఉదయం వేళలో మొక్క మొదళ్ల వద్ద మాత్రమే పోయండి. "
                            "మీరు వీటిని కుండీలలో పెంచుతున్నారా లేక పొలంలో సాగు చేస్తున్నారా?"
                        ),
                        "te-en": (
                            "Roses మీద black spots లేదా white powdery layer ఉంటే అది fungal infection కావచ్చు. "
                            "Infected leaves prune చేసి తీసేయండి, ఇంకా ఆకులు తడవకుండా morning time లో root zone వద్ద మాత్రమే water ఇవ్వండి. "
                            "మీరు గులాబీ మొక్కలను pots లో పెంచుతున్నారా లేక open field లో వేస్తున్నారా?"
                        ),
                        "en-IN": (
                            "Black spots or white powdery coating on rose leaves usually indicate fungal black spot or powdery mildew. "
                            "Prune and discard infected leaves, improve air circulation, and water only at the base in the morning. "
                            "Are your roses grown in pots or in an open field bed?"
                        ),
                    }[language],
                    follow_up_questions={
                        "te-IN": [
                            "కుండీలలో పెంచుతున్నామా లేదా పొలంలోనా?",
                            "మొగ్గలపై చిన్న పురుగులు కూడా ఉన్నాయా?",
                        ],
                        "te-en": [
                            "Pots లో ఉన్నాయా లేక open field లో ఉన్నాయా?",
                            "Buds మీద small insects కూడా కనిపిస్తున్నాయా?",
                        ],
                        "en-IN": [
                            "Are they in pots or open field beds?",
                            "Do you also see tiny insects on new buds?",
                        ],
                    }[language],
                    detected_topic="Rose - Fungal Leaf Care",
                    assistant_mode="demo",
                )
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "గులాబీ మరియు పూల మొక్కలు బాగా పూయడానికి రోజుకు 5–6 గంటల ఎండ, వాడిపోయిన పూలను కత్తిరించడం (deadheading), మరియు వర్మీకంపోస్ట్ ఇవ్వడం చాలా ముఖ్యం. "
                        "కొత్త మొగ్గలపై పేనుబంక లేదా తామర పురుగులు ఉంటే సాయంత్రం వేళ వేప నూనె పిచికారీ చేయండి. "
                        "మొక్కలో ఎండ తగ్గుతోందా లేక మొగ్గలు రాలిపోతున్నాయా?"
                    ),
                    "te-en": (
                        "Roses మరియు flower plants బాగా bloom అవ్వాలంటే 5-6 hours sunlight, faded flowers pruning, మరియు balanced vermicompost/potash ఇవ్వాలి. "
                        "Buds మీద aphids లేదా thrips ఉంటే evening time లో neem oil spray చేయడం safe గా పనిచేస్తుంది. "
                        "మీ plants లో buds drop అవుతున్నాయా లేక flowering తగ్గిందా?"
                    ),
                    "en-IN": (
                        "For healthy blooms in roses and flower crops, ensure 5–6 hours of sunlight, prune spent flowers regularly, and feed with vermicompost or potash-rich nutrition. "
                        "If aphids or thrips appear on tender buds, spray neem oil in the cool evening. "
                        "Are you seeing bud drop, or mainly fewer flowers?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "మొగ్గలు ఎండి రాలిపోతున్నాయా?",
                        "రోజుకు ఎన్ని గంటలు ఎండ తగులుతోంది?",
                    ],
                    "te-en": [
                        "Buds dry అయి drop అవుతున్నాయా?",
                        "Daily ఎంత sunlight వస్తోంది?",
                    ],
                    "en-IN": [
                        "Are buds drying and dropping?",
                        "How many hours of sunlight do the plants get?",
                    ],
                }[language],
                detected_topic="Rose & Flower - Bloom Care",
                assistant_mode="demo",
            )

        if topic in ("vegetables_general", "pests_general"):
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "మీరు చెప్పిన వివరాలను బట్టి ముందుగా పురుగు సోకిన ఆకులు లేదా కాయలను ఏరి దూరంగా వేయండి, పొలంలో పసుపు జిగురు అట్టలు పెట్టండి. "
                        "సాయంత్రం వేళ వేప నూనె పిచికారీ చేయడం వల్ల చీడపీడల ఉధృతి తగ్గుతుంది, అవసరమైతే స్థానిక ఆర్బీకే సలహా తీసుకోండి. "
                        "ఇది ఆకులపై మచ్చల సమస్యా లేక కాయ లేదా కొమ్మ తొలుచు పురుగు సమస్యా?"
                    ),
                    "te-en": (
                        "మీ details ప్రకారం, ముందుగా damaged leaves లేదా fruits తీసేసి, ఎకరాకు yellow sticky traps పెట్టండి. "
                        "Evening time లో neem oil spray తో start చేసి, heavy infestation ఉంటే RBK officer ని సంప్రదించండి. "
                        "ప్రధానంగా leaves మీద spots/curling ఉందా లేక shoot/fruit borer holes ఉన్నాయా?"
                    ),
                    "en-IN": (
                        "Based on your update, start by removing heavily affected shoots or fruits and setting up yellow sticky traps. "
                        "An evening neem oil spray helps slow down early pests; consult your local RBK officer if infestation is heavy. "
                        "Are you mainly seeing leaf spots/curling or borer holes in shoots and fruits?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "ఆకులపై మచ్చలు లేదా ముడత ఉంది",
                        "కొమ్మ లేదా కాయలో పురుగు రంధ్రాలు ఉన్నాయి",
                    ],
                    "te-en": [
                        "Leaves మీద spots లేదా curling ఉంది",
                        "Shoot లేదా fruit లో borer holes ఉన్నాయి",
                    ],
                    "en-IN": [
                        "Seeing leaf spots or curling",
                        "Seeing borer holes in shoots or fruits",
                    ],
                }[language],
                detected_topic="Pest & Vegetable Follow-up",
                assistant_mode="demo",
            )

        if topic == "fertilizer":
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "నత్రజని (యూరియా) ఎప్పుడూ ఒకేసారి కాకుండా 2–3 విడతలుగా ఇవ్వడం వల్ల మొక్కలు బాగా గ్రహిస్తాయి మరియు పురుగుల ఉధృతి తగ్గుతుంది. "
                        "డీఏపీ లేదా సూపర్ ఫాస్ఫేట్ నాటేటప్పుడే వేస్తే వేర్లు బలంగా పెరుగుతాయి, దానితో పాటు పశువుల ఎరువు లేదా వర్మీకంపోస్ట్ వాడండి. "
                        "మీ పొలానికి గత ఏడాది మట్టి పరీక్ష చేయించారా?"
                    ),
                    "te-en": (
                        "Urea ను ఎప్పుడూ single dose కాకుండా 2-3 split doses లో ఇస్తే nutrient uptake పెరిగి pest attack తగ్గుతుంది. "
                        "Basal dose లో DAP మరియు organic compost/vermicompost కలిపి ఇస్తే root growth strong గా ఉంటుంది. "
                        "మీ field లో recent గా soil test చేయించారా, ఇంకా crop stage ఏంటి?"
                    ),
                    "en-IN": (
                        "Splitting nitrogen (urea) into 2–3 doses improves uptake and prevents excessive lush growth that attracts pests. "
                        "Apply phosphorus (DAP) at sowing along with well-decomposed compost or vermicompost for strong roots. "
                        "Have you done a soil health test recently, and what stage is your crop in?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "మట్టి పరీక్ష చేయించలేదు, ఎకరాకు మోతాదు చెప్పండి",
                        "ఎర్ర నేలకు ఏ ఎరువులు మంచివి?",
                    ],
                    "te-en": [
                        "Soil test చేయించలేదు, general schedule చెప్పండి",
                        "Red soil కి ఏ nutrients important?",
                    ],
                    "en-IN": [
                        "Haven't tested soil yet, suggest a general schedule",
                        "Which nutrients are important for red soil?",
                    ],
                }[language],
                detected_topic="Fertilizer Schedule Advice",
                assistant_mode="demo",
            )

        if topic == "irrigation":
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "వర్షాలు లేదా నల్ల రేగడి భూములలో నీరు నిలిస్తే వెంటనే కాలువల ద్వారా అదనపు నీటిని బయటకు పంపాలి, లేకుంటే వేరు కుళ్లు వస్తుంది. "
                        "డ్రిప్ సాగులో ఉదయం వేళ నీరు ఇచ్చి, వేలితో 4 అంగుళాల లోతులో తేమను చూసి తదుపరి తడి ఇవ్వండి. "
                        "మొక్కలు వాడిపోయినట్లు లేదా ఆకులు పసుపుగా మారినట్లు కనిపిస్తున్నాయా?"
                    ),
                    "te-en": (
                        "Heavy black soil లేదా rain తర్వాత water నిలిస్తే వెంటనే drainage channels తీయండి, లేకపోతే root rot వస్తుంది. "
                        "Drip irrigation morning time లో నడిపి, 4 inches depth లో soil moisture check చేశాకే next irrigation ఇవ్వండి. "
                        "ప్రస్తుతం plants లో wilting లేదా yellowing కనిపిస్తోందా?"
                    ),
                    "en-IN": (
                        "In black soils or after heavy rain, open shallow drainage channels quickly so standing water does not cause root rot. "
                        "With drip irrigation, run water in the morning and check soil moisture 4 inches deep before the next cycle. "
                        "Are the plants showing any wilting or leaf yellowing?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "కొన్ని మొక్కలు వాడిపోతున్నాయి",
                        "వర్షం తర్వాత ఆకులు పసుపుగా మారాయి",
                    ],
                    "te-en": [
                        "కొన్ని plants wilt అవుతున్నాయి",
                        "Rain తర్వాత leaves yellow అయ్యాయి",
                    ],
                    "en-IN": [
                        "Some plants are wilting",
                        "Leaves turned yellow after rain",
                    ],
                }[language],
                detected_topic="Irrigation & Root Health",
                assistant_mode="demo",
            )

        return AssistantReply(
            reply_text={
                "te-IN": (
                    "మీరు చెప్పిన వివరాలు నమోదు చేశాను. మీ పంట ఆరోగ్యంగా ఉండటానికి క్రమం తప్పకుండా పొలాన్ని గమనించడం మరియు సమతుల్య ఎరువులు వాడటం చాలా అవసరం. "
                    "గత 10 రోజుల్లో ఏదైనా ఎరువు లేదా మందు పిచికారీ చేశారా? అలాగే నేల తడి ఎలా ఉంది?"
                ),
                "te-en": (
                    "మీరు చెప్పిన details note చేశాను. Crop recovery కోసం regular field scouting మరియు balanced nutrition చాలా ముఖ్యం. "
                    "గత 10 days లో ఏదైనా fertilizer లేదా spray చేశారా? Soil moisture ఎలా ఉంది?"
                ),
                "en-IN": (
                    "Thank you for sharing those details. Regular scouting and balanced nutrition will help your crop recover steadily. "
                    "Have you applied any fertilizer or spray in the last 10 days, and how is the soil moisture right now?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "గత 10 రోజుల్లో ఏదైనా మందు వేశారా?",
                    "పొలంలో తడి ఎక్కువగా ఉందా, తక్కువగా ఉందా?",
                ],
                "te-en": [
                    "Last 10 days లో ఏదైనా spray చేశారా?",
                    "Field లో moisture ఎక్కువగా ఉందా తక్కువగా ఉందా?",
                ],
                "en-IN": [
                    "Any fertilizer or spray applied in the last 10 days?",
                    "Is the soil overly wet or dry right now?",
                ],
            }[language],
            detected_topic="Crop Follow-up Assessment",
            assistant_mode="demo",
        )

    def _paddy_initial_reply(self, topic: str, language: LanguageCode) -> AssistantReply:
        if topic == "paddy_yellowing":
            return AssistantReply(
                reply_text={
                    "te-IN": (
                        "వరి ఆకులు పసుపు రంగులోకి మారడానికి నత్రజని లోపం, జింక్ లోపం లేదా నీరు ఎక్కువగా నిల్వ ఉండటం ప్రధాన కారణాలు కావచ్చు. "
                        "సరైన పరిష్కారం చెప్పడానికి నాకు రెండు విషయాలు చెప్పండి: పసుపు రంగు ముందుగా కింది పాత ఆకులలో మొదలైందా, పై కొత్త ఆకులలో ఉందా? "
                        "అలాగే వరి నాటి ఎన్ని రోజులు అయింది?"
                    ),
                    "te-en": (
                        "Paddy leaves పసుపుగా మారడానికి nitrogen deficiency, zinc deficiency, లేదా excess water stagnation కారణం కావచ్చు. "
                        "Correct గా guide చేయడానికి రెండు details చెప్పండి: ముందుగా కింది older leaves yellow అయ్యాయా లేక పై new leaves ఆ? "
                        "ఇంకా నాటి ఎన్ని days అయింది?"
                    ),
                    "en-IN": (
                        "Yellowing in paddy leaves is commonly caused by nitrogen or zinc deficiency, or waterlogging. "
                        "To narrow this down, did the yellowing start on the older lower leaves or the newer upper leaves? "
                        "Also, how many days ago was the crop transplanted?"
                    ),
                }[language],
                follow_up_questions={
                    "te-IN": [
                        "కింది పాత ఆకులు పసుపుగా ఉన్నాయి",
                        "పై కొత్త ఆకులు పసుపుగా ఉన్నాయి, 25 రోజులు అయింది",
                    ],
                    "te-en": [
                        "కింది lower leaves yellow గా ఉన్నాయి, 25 days అయింది",
                        "పై new leaves yellow గా ఉన్నాయి",
                    ],
                    "en-IN": [
                        "Lower older leaves are yellow, 25 days old",
                        "Upper new leaves are turning yellow",
                    ],
                }[language],
                detected_topic="Paddy - Leaf Yellowing",
                assistant_mode="demo",
            )

        return AssistantReply(
            reply_text={
                "te-IN": (
                    "వరి పంటలో ఆకుపచ్చదనం మరియు పిలకలు బాగా రావాలంటే పొలంలో 2–3 సెం.మీ నీరు మాత్రమే ఉంచి కలుపును నియంత్రించాలి. "
                    "ప్రస్తుతం మీ వరి ఏ దశలో ఉంది — పిలకల దశ, పొట్ట దశ, లేదా వెన్ను దశ? "
                    "ఆకుల రంగు మారడం, మచ్చలు లేదా పురుగులు ఏవైనా కనిపిస్తున్నాయా?"
                ),
                "te-en": (
                    "Paddy crop లో healthy tillers కోసం field లో 2-3 cm shallow water maintain చేసి weeds control చేయాలి. "
                    "ప్రస్తుతం మీ crop ఏ stage లో ఉంది — tillering, booting, లేదా panicle stage? "
                    "Leaves మీద spots, yellowing, లేదా insects ఏమైనా కనిపిస్తున్నాయా?"
                ),
                "en-IN": (
                    "For healthy paddy tillering, maintain shallow 2–3 cm water and keep weeds under control. "
                    "What stage is your crop in right now—tillering, panicle initiation, or flowering? "
                    "Are you seeing yellowing, leaf spots, or any insects?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "పిలకల దశలో ఆకులు పసుపుగా మారుతున్నాయి",
                    "మొక్కల మొదళ్లలో దోమలు కనిపిస్తున్నాయి",
                ],
                "te-en": [
                    "Tillering stage లో leaves yellow అవుతున్నాయి",
                    "Stem base దగ్గర hoppers కనిపిస్తున్నాయి",
                ],
                "en-IN": [
                    "Tillering stage, leaves are turning yellow",
                    "Noticing brown spots and insects",
                ],
            }[language],
            detected_topic="Paddy - Crop Advisory",
            assistant_mode="demo",
        )

    def _chilli_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "మిర్చి పంటలో ఆకు ముడత లేదా తెగులు సమస్య ఎక్కువగా తామర పురుగులు (thrips), నల్లి (mites), లేదా వైరస్ వల్ల వస్తుంది. "
                    "ఆకుల అడుగు భాగంలో చిన్న పురుగులు లేదా సాలీడు గూడులాంటివి కనిపిస్తున్నాయా? "
                    "అలాగే ఆకులు పైకి ముడుచుకున్నాయా లేక కిందికి వంగాయా?"
                ),
                "te-en": (
                    "Mirchi crop లో leaf curl problem ఎక్కువగా thrips, mites, లేదా viral infection వల్ల వస్తుంది. "
                    "Leaf underside లో tiny insects కానీ web లాంటిది కానీ కనిపిస్తుందా? "
                    "అలాగే leaves పైకి curl అయ్యాయా లేక కిందికి bend అయ్యాయా?"
                ),
                "en-IN": (
                    "Leaf curl in chilli is most often caused by thrips, mites, or a sucking-pest transmitted virus. "
                    "When you inspect the underside of the leaves, do you see tiny insects or fine webbing? "
                    "Also, are the leaf margins curling upward or downward?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "ఆకు అడుగున చిన్న పురుగులు ఉన్నాయి, పైకి ముడుచుకున్నాయి",
                    "పూత మరియు కాయలు రాలిపోతున్నాయి",
                ],
                "te-en": [
                    "Underside లో tiny insects ఉన్నాయి, leaves పైకి curl అయ్యాయి",
                    "Flower drop కూడా ఉంది",
                ],
                "en-IN": [
                    "Tiny insects underneath and upward curling",
                    "Leaves curling downward with flower drop",
                ],
            }[language],
            detected_topic="Chilli - Leaf Curl & Pests",
            assistant_mode="demo",
        )

    def _cotton_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "పత్తి పంటలో తెల్లదోమ, పచ్చదోమ మరియు గులాబీ రంగు పురుగు నుండి రక్షణ కోసం ఎకరాకు పసుపు జిగురు అట్టలు మరియు లింగాకర్షక బుట్టలు పెట్టడం చాలా ఉపయోగకరం. "
                    "మీ పత్తి పంట ఎన్ని రోజుల వయసులో ఉంది — పూత దశ లేదా కాయ దశ? "
                    "ఆకుల అడుగున తెల్లని పురుగులు కానీ, పూతలో గులాబీ పురుగు కానీ కనిపిస్తున్నాయా?"
                ),
                "te-en": (
                    "Cotton crop లో whitefly (తెల్లదోమ) మరియు pink bollworm control కోసం yellow sticky traps మరియు pheromone traps చాలా effective గా పనిచేస్తాయి. "
                    "మీ cotton crop ఎన్ని days old, flowering stage లో ఉందా లేక boll stage లో ఉందా? "
                    "ఆకుల కింద insects కానీ, flowers/bolls లో పురుగు కానీ కనిపిస్తుందా?"
                ),
                "en-IN": (
                    "In cotton, yellow sticky traps and pheromone traps are key for early control of whitefly and pink bollworm. "
                    "How old is your cotton crop—is it in the flowering or boll formation stage? "
                    "Do you see whiteflies under the leaves or larvae inside flowers and bolls?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "60 రోజుల పంట, తెల్లదోమ కనిపిస్తోంది",
                    "కాయ దశలో గులాబీ పురుగు అనుమానం ఉంది",
                ],
                "te-en": [
                    "60 days crop, whitefly కనిపిస్తోంది",
                    "Boll stage లో pink bollworm holes ఉన్నాయి",
                ],
                "en-IN": [
                    "60 days old, seeing whiteflies under leaves",
                    "Boll stage, noticing larvae in flowers",
                ],
            }[language],
            detected_topic="Cotton - Pest Management",
            assistant_mode="demo",
        )

    def _tomato_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "టమాటా తోటలో కింది ఎండిన ఆకులను తీసివేయడం మరియు మొక్కలకు కర్రలతో ఊతం (staking) ఇవ్వడం వల్ల ఆకు మచ్చ మరియు కాయ కుళ్లు తగ్గుతాయి. "
                    "ప్రస్తుతం మీ టమాటా మొక్కలపై నల్ల మచ్చలు ఉన్నాయా, లేక ఆకులు ముడుచుకుంటున్నాయా? "
                    "నీటిని డ్రిప్ ద్వారా ఇస్తున్నారా లేక సాళ్లలో పెడుతున్నారా?"
                ),
                "te-en": (
                    "Tomato crop లో lower damaged leaves తీసేసి staking చేయడం వల్ల blight spots మరియు fruit rot తగ్గుతాయి. "
                    "ప్రస్తుతం leaves మీద dark spots ఉన్నాయా లేక ఆకులు curl అవుతున్నాయా? "
                    "మీరు drip irrigation వాడుతున్నారా లేక furrow irrigation ఆ?"
                ),
                "en-IN": (
                    "In tomato, pruning old lower leaves and staking plants keeps foliage dry and reduces blight and fruit rot. "
                    "Are you noticing dark spots on older leaves or curling on the top shoots? "
                    "Are you using drip irrigation or flood/furrow irrigation?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "కింది ఆకులపై నల్ల మచ్చలు ఉన్నాయి",
                    "డ్రిప్ వాడుతున్నాం, కాయలపై పురుగు ఉంది",
                ],
                "te-en": [
                    "Lower leaves మీద dark spots ఉన్నాయి",
                    "Drip irrigation ఉంది, fruit borer కనిపిస్తోంది",
                ],
                "en-IN": [
                    "Dark spots on lower leaves",
                    "Using drip irrigation, seeing fruit borer",
                ],
            }[language],
            detected_topic="Tomato - Disease & Pests",
            assistant_mode="demo",
        )

    def _flowers_initial_reply(self, user_text: str, language: LanguageCode) -> AssistantReply:
        is_rose = _contains_any(user_text, ("rose", "roses", "gulabi", "గులాబీ"))
        plant_te = "గులాబీ మొక్కల" if is_rose else "పూల మొక్కల"
        plant_teng = "Rose plants" if is_rose else "Flower plants"
        plant_en = "roses" if is_rose else "flower crops"
        return AssistantReply(
            reply_text={
                "te-IN": (
                    f"{plant_te}లో మంచి పూత రావాలంటే రోజుకు 5–6 గంటల ఎండ, వాడిన పూలు మరియు ఎండిన కొమ్మలను కత్తిరించడం, మరియు ఉదయం వేళ మొదళ్ల వద్ద మాత్రమే నీరు పోయడం చాలా ముఖ్యం. "
                    "వర్మీకంపోస్ట్ లేదా పొటాష్ సమతుల్య ఎరువు వేస్తే మొగ్గలు బలంగా వస్తాయి, అలాగే ఆకులపై నల్ల మచ్చలు లేదా పేనుబంక ఉంటే వేప నూనె పిచికారీ చేయండి. "
                    "మీ మొక్కల ఆకులపై మచ్చలు లేదా బూజు కనిపిస్తోందా, లేక మొగ్గలు రాలిపోతున్నాయా?"
                ),
                "te-en": (
                    f"{plant_teng} బాగా పెరిగి ఎక్కువ blooms రావాలంటే daily 5-6 hours sunlight, dead flower pruning, మరియు morning time లో root base వద్ద మాత్రమే watering చేయాలి. "
                    "15 రోజులకు ఒకసారి vermicompost వేసి, buds మీద aphids లేదా leaves మీద black spots ఉంటే evening లో neem oil spray చేయండి. "
                    "ప్రస్తుతం ఆకుల మీద black spots/white powder ఉందా లేక మొగ్గలు రాలిపోతున్నాయా?"
                ),
                "en-IN": (
                    f"To keep {plant_en} healthy and blooming, give 5–6 hours of sunlight, prune spent blooms and weak twigs, and water at the soil base in the morning so leaves stay dry. "
                    "Feed with vermicompost every 2–3 weeks and use an evening neem oil spray if you spot aphids or thrips on buds. "
                    "Are you noticing black spots or white powder on the leaves, or are buds dropping?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "ఆకులపై నల్ల మచ్చలు లేదా తెల్ల బూజు ఉంది",
                    "మొగ్గలు రావడం లేదు లేదా రాలిపోతున్నాయి",
                ],
                "te-en": [
                    "Leaves మీద black spots లేదా white powder ఉంది",
                    "Buds రావడం లేదు లేదా drop అవుతున్నాయి",
                ],
                "en-IN": [
                    "Seeing black spots or white powder on leaves",
                    "Not getting enough blooms or buds are dropping",
                ],
            }[language],
            detected_topic="Rose & Flower - Care Advisory",
            assistant_mode="demo",
        )

    def _vegetables_initial_reply(self, user_text: str, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "కూరగాయల సాగులో ఎత్తైన బెడ్లు (raised beds), మల్చింగ్ మరియు ఉదయం వేళ సమానంగా నీరు ఇవ్వడం వల్ల వేరు తెగులు తగ్గి దిగుబడి పెరుగుతుంది. "
                    "పసుపు జిగురు అట్టలు పెట్టి, పురుగులు లేదా ఆకు మచ్చలు కనిపించిన వెంటనే వేప నూనె పిచికారీ ప్రారంభించండి. "
                    "మీరు ఏ కూరగాయ పంట సాగు చేస్తున్నారు — వంకాయ, బెండ, ఉల్లి లేదా తీగ జాతి పంటా? ఆకులపై మచ్చలు లేదా కాయలలో పురుగు ఉందా?"
                ),
                "te-en": (
                    "Vegetable crops లో raised beds, proper drainage, మరియు morning watering వల్ల root rot తగ్గి yield బాగుంటుంది. "
                    "Yellow sticky traps పెట్టి, sucking pests లేదా leaf spots కనిపించగానే neem oil spray start చేయండి. "
                    "మీరు ఏ vegetable వేస్తున్నారు (brinjal, okra, onion, gourds), ఇంకా leaves curling ఉందా లేక borer holes ఉన్నాయా?"
                ),
                "en-IN": (
                    "For vegetable crops, good drainage, regular morning watering, and yellow sticky traps help prevent both root rot and early pest buildup. "
                    "If you spot sucking pests or mild leaf spots, start with neem oil spray in the evening and remove affected leaves. "
                    "Which vegetable are you growing, and are you seeing leaf spots, curling, or fruit borer holes?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "ఆకులపై మచ్చలు లేదా ముడత ఉంది",
                    "కొమ్మ లేదా కాయలో పురుగు రంధ్రాలు ఉన్నాయి",
                ],
                "te-en": [
                    "Leaves మీద spots లేదా curling ఉంది",
                    "Shoot లేదా fruit లో borer holes ఉన్నాయి",
                ],
                "en-IN": [
                    "Leaves have spots or curling",
                    "Seeing borer holes in shoots or fruits",
                ],
            }[language],
            detected_topic="Vegetables - Crop & Pest Care",
            assistant_mode="demo",
        )

    def _pests_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "పురుగులు లేదా ఆకు తెగుళ్లు కనిపించినప్పుడు ముందుగా తీవ్రంగా దెబ్బతిన్న ఆకులను తొలగించి, పొలంలో పసుపు/నీలి జిగురు అట్టలు పెట్టండి. "
                    "ప్రారంభ దశలో సాయంత్రం వేళ వేప నూనె పిచికారీ చేయడం సురక్షితం; ఉధృతి ఎక్కువైతే స్థానిక ఆర్బీకే లేదా కెవికె అధికారిని సంప్రదించి సరైన మందు వాడండి. "
                    "మీరు ఏ పంట లేదా మొక్క గురించి అడుగుతున్నారు? ఆకులపై మచ్చలు, బూజు లేదా చిన్న పురుగులలో ఏది కనిపిస్తోంది?"
                ),
                "te-en": (
                    "Pests లేదా leaf disease కనిపించినప్పుడు ముందుగా heavily affected leaves తీసేసి, yellow/blue sticky traps పెట్టండి. "
                    "Early stage లో evening time లో neem oil spray safe గా పనిచేస్తుంది; heavy attack ఉంటే local RBK/KVK guidance తీసుకోండి. "
                    "ఇది ఏ crop లేదా plant లో ఉంది, ఇంకా leaves మీద spots, white powder, లేక insects ఏది కనిపిస్తోంది?"
                ),
                "en-IN": (
                    "When pests or leaf diseases appear, first remove heavily affected leaves and place yellow or blue sticky traps for early control. "
                    "An evening neem oil spray works well at early stages; for severe spread, verify targeted treatment with your local RBK or KVK officer. "
                    "Which crop or plant is affected, and do you see spots, powdery coating, or insects?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "ఆకుల అడుగున చిన్న పురుగులు ఉన్నాయి",
                    "ఆకులపై నల్ల మచ్చలు లేదా తెల్ల బూజు ఉంది",
                ],
                "te-en": [
                    "Leaves కింద tiny insects ఉన్నాయి",
                    "Leaves మీద black spots లేదా white powder ఉంది",
                ],
                "en-IN": [
                    "Seeing tiny insects under the leaves",
                    "Seeing dark spots or white powder on leaves",
                ],
            }[language],
            detected_topic="Pest & Disease Control",
            assistant_mode="demo",
        )

    def _fertilizer_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "సమతుల్య పోషణ కోసం సేంద్రియ ఎరువు (పశువుల ఎరువు లేదా వర్మీకంపోస్ట్) తో పాటు యూరియాను ఒకేసారి కాకుండా 2–3 విడతలుగా వేయడం వల్ల ఖర్చు తగ్గి దిగుబడి పెరుగుతుంది. "
                    "డీఏపీ లేదా సూపర్ ఫాస్ఫేట్ నాటే సమయంలో బేసల్ డోసుగా వేస్తే వేరు వ్యవస్థ బలంగా ఉంటుంది. "
                    "మీరు ఏ పంటకు ఎరువు వేయాలనుకుంటున్నారు, నాటి ఎన్ని రోజులు అయింది?"
                ),
                "te-en": (
                    "Balanced nutrition కోసం organic compost/vermicompost తో పాటు urea ను 2-3 split doses లో వేస్తే cost తగ్గి yield పెరుగుతుంది. "
                    "DAP లేదా phosphorus ను sowing/transplanting time లో basal dose గా ఇస్తే root growth strong గా ఉంటుంది. "
                    "మీరు ఏ crop కోసం అడుగుతున్నారు, ఇంకా crop ఎన్ని days old?"
                ),
                "en-IN": (
                    "For balanced nutrition, combine organic compost or vermicompost with split doses of nitrogen (urea) rather than applying it all at once. "
                    "Apply phosphorus (DAP) as a basal dose at planting to build strong roots. "
                    "Which crop are you fertilizing, and how many days old is it?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "వరి పంటకు 25 రోజుల పైపాటు కోసం",
                    "పూల లేదా కూరగాయల మొక్కలకు సేంద్రియ ఎరువు",
                ],
                "te-en": [
                    "Paddy 25 days top-dressing కోసం",
                    "Vegetables లేదా flowers కి compost/NPK కోసం",
                ],
                "en-IN": [
                    "25-day paddy top-dressing",
                    "Compost and NPK for vegetables or flowers",
                ],
            }[language],
            detected_topic="Soil & Fertilizer Planning",
            assistant_mode="demo",
        )

    def _irrigation_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "పంటలకు ఉదయం వేళలో వేర్ల వద్ద నీరు ఇవ్వడం వల్ల ఆవిరి నష్టం తగ్గి, ఆకులపై ఫంగస్ తెగుళ్లు రాకుండా ఉంటాయి. "
                    "పూత మరియు కాయ దశలో తేమ లోపించకుండా చూసుకుంటూనే, వర్షాకాలంలో నీరు నిల్వ ఉండకుండా డ్రైనేజీ ఏర్పాటు చేయాలి. "
                    "మీరు ఏ పంట సాగు చేస్తున్నారు? నేల ఎర్ర నేలా లేక నల్ల రేగడి భూమా?"
                ),
                "te-en": (
                    "Crops కి morning time లో root zone వద్ద watering చేయడం వల్ల evaporation తగ్గి fungal diseases కూడా రావు. "
                    "Flowering stage లో moisture తగ్గకుండా చూస్తూ, excess rain water నిల్వ అవ్వకుండా drainage maintain చేయాలి. "
                    "మీరు ఏ crop వేస్తున్నారు, ఇంకా మీ soil red soil ఆ లేక black soil ఆ?"
                ),
                "en-IN": (
                    "Watering at the root zone in the morning reduces evaporation and helps prevent fungal leaf diseases. "
                    "Keep moisture steady during flowering, while ensuring excess rainwater can drain out easily. "
                    "Which crop are you watering, and is your soil red loamy or heavy black soil?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "నల్ల రేగడి భూమి, వర్షంతో నీరు నిలిచింది",
                    "ఎర్ర నేల, డ్రిప్ ఎంత సేపు నడపాలి?",
                ],
                "te-en": [
                    "Black soil, rain వల్ల water నిలిచింది",
                    "Red soil, drip irrigation ఎంత time ఇవ్వాలి?",
                ],
                "en-IN": [
                    "Black soil with waterlogging after rain",
                    "Red soil, how long to run drip?",
                ],
            }[language],
            detected_topic="Irrigation & Drainage",
            assistant_mode="demo",
        )

    def _general_initial_reply(self, language: LanguageCode) -> AssistantReply:
        return AssistantReply(
            reply_text={
                "te-IN": (
                    "నమస్కారం రైతన్నా! నేను కిసాన్‌వాయిస్ ఏఐని. వరి, మిర్చి, పత్తి, కూరగాయలు, పూల మొక్కలు, ఎరువులు మరియు నీటి యాజమాన్యంపై మీకు వెంటనే సహాయం చేయగలను. "
                    "మీరు ప్రస్తుతం ఏ పంట లేదా మొక్క గురించి అడుగుతున్నారు? ఆకుల రంగు మారడం, పురుగులు లేదా ఎరువులలో ఏ సమస్య ఉంది?"
                ),
                "te-en": (
                    "నమస్కారం! నేను KisanVoice AI. Paddy, mirchi, cotton, vegetables, roses/flowers, pests, fertilizer, లేదా irrigation మీద వెంటనే help చేయగలను. "
                    "మీరు ఏ crop లేదా plant గురించి అడుగుతున్నారు? Leaves yellowing, pests, లేదా care tips లో ఏది కావాలి?"
                ),
                "en-IN": (
                    "Namaste! I am KisanVoice AI. I can help with paddy, chilli, cotton, vegetables, flowers/roses, pest control, fertilizers, and irrigation. "
                    "Which crop or plant are you growing, and what issue or care question do you have today?"
                ),
            }[language],
            follow_up_questions={
                "te-IN": [
                    "నా వరి పంట ఆకులు పసుపుగా మారుతున్నాయి",
                    "గులాబీ మొక్కల సంరక్షణ ఎలా చేయాలి?",
                ],
                "te-en": [
                    "Naa paddy leaves yellow గా అవుతున్నాయి",
                    "Rose plants కి మంచి care మరియు blooming tips చెప్పండి",
                ],
                "en-IN": [
                    "My paddy leaves are turning yellow",
                    "How do I care for rose plants and prevent pests?",
                ],
            }[language],
            detected_topic="General Crop Consultation",
            assistant_mode="demo",
        )
