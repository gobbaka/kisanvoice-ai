"""API, speech helper, fallback, and Demo Mode tests for KisanVoice AI."""

import asyncio
import sys
import time
from types import SimpleNamespace
from pathlib import Path

import httpx

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings
from app.main import create_app
from app.services.speech import (
    GTTS_TIMEOUT_SECONDS,
    _extract_retry_after_seconds,
    resolve_tts_language,
    sanitize_audio_mime_type,
)


def _demo_app():
    settings = Settings(
        gemini_api_key="",
        demo_mode=True,
        enable_gtts_demo_fallback=False,
    )
    return create_app(settings)


def test_config_key_and_placeholder_handling(monkeypatch) -> None:
    monkeypatch.delenv("ENABLE_GTTS_DEMO_FALLBACK", raising=False)
    assert Settings(_env_file=None).enable_gtts_demo_fallback is True
    assert Settings(gemini_api_key="", demo_mode=False).is_gemini_enabled is False
    assert Settings(gemini_api_key="   ", demo_mode=False).is_gemini_enabled is False
    assert (
        Settings(gemini_api_key="your_api_key_here", demo_mode=False).is_gemini_enabled
        is False
    )
    assert (
        Settings(gemini_api_key="test-key-123", demo_mode=True).is_gemini_enabled
        is False
    )
    assert (
        Settings(gemini_api_key="test-key-123", demo_mode=False).is_gemini_enabled
        is True
    )


def test_speech_helpers() -> None:
    assert sanitize_audio_mime_type("audio/webm;codecs=opus") == "audio/webm"
    assert sanitize_audio_mime_type("audio/ogg; codecs=opus") == "audio/ogg"
    assert sanitize_audio_mime_type("audio/mp4") == "audio/m4a"
    assert sanitize_audio_mime_type("unknown/type") == "audio/webm"

    assert resolve_tts_language("Hello farmer", "te-IN") == "te-IN"
    assert resolve_tts_language("నమస్కారం", "en-IN") == "en-IN"
    assert resolve_tts_language("Paddy leaves పసుపుగా ఉన్నాయి", "te-en") == "te-IN"
    assert resolve_tts_language("Paddy leaves are yellow", "te-en") == "en-IN"
    assert (
        _extract_retry_after_seconds(
            RuntimeError("Quota exceeded. Please retry in 21h43m12s.")
        )
        == 21 * 60 * 60 + 43 * 60 + 12
    )


def test_gtts_synthesis_uses_bounded_network_timeout(monkeypatch) -> None:
    calls: list[dict] = []

    class FakeGTTS:
        def __init__(self, **kwargs) -> None:
            calls.append(kwargs)

        def write_to_fp(self, buffer) -> None:
            buffer.write(b"ID3")

    monkeypatch.setitem(sys.modules, "gtts", SimpleNamespace(gTTS=FakeGTTS))
    app = _demo_app()

    audio = app.state.speech_service._synthesize_with_gtts(
        "Hello farmer",
        "en-IN",
    )

    assert audio == b"ID3"
    assert calls == [
        {
            "text": "Hello farmer",
            "lang": "en",
            "tld": "co.in",
            "slow": False,
            "timeout": GTTS_TIMEOUT_SECONDS,
        }
    ]


def test_health_and_frontend_assets_served() -> None:
    app = _demo_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            health_res = await client.get("/api/health")
            assert health_res.status_code == 200
            health = health_res.json()
            assert health["status"] == "ok"
            assert health["mode"] == "demo"
            assert health["gemini_configured"] is False
            codes = [item["code"] for item in health["supported_languages"]]
            assert codes == ["te-IN", "te-en", "en-IN"]

            index_res = await client.get("/")
            assert index_res.status_code == 200
            assert "KisanVoice AI" in index_res.text
            assert "noticeBanner" in index_res.text
            assert "maximum-scale=1.0" not in index_res.text
            assert "user-scalable=no" not in index_res.text
            assert "samplePrompts" not in index_res.text
            assert "AI guidance is advisory. Verify pesticide use and dosage with your local RBK, KVK or agricultural officer." in index_res.text
            assert "aria-pressed" in index_res.text
            assert "historyPanel" in index_res.text
            assert "retryAudioBtn" in index_res.text

            js_res = await client.get("/static/app.js")
            assert js_res.status_code == 200
            assert "MediaRecorder" in js_res.text
            assert "AI సూచనలు ప్రాథమిక సమాచారం మాత్రమే. పురుగుమందుల వాడకం, మోతాదును స్థానిక RBK, KVK లేదా వ్యవసాయ అధికారితో నిర్ధారించుకోండి." in js_res.text
            assert "SAMPLE_PROMPTS" not in js_res.text
            assert "VAD_SILENCE_STOP_MS" in js_res.text
            assert "kisanvoice_conversations_v1" in js_res.text
            assert "lockedVoiceNames" in js_res.text
            assert "hasTeluguScript" in js_res.text
            assert 'showNotice(t("errNoTeluguVoice")' not in js_res.text
            assert "updateModeBadge(data.assistant_mode)" in js_res.text

            css_res = await client.get("/static/styles.css")
            assert css_res.status_code == 200

    asyncio.run(run())


def test_specific_topics_roses_vegetables_and_pests() -> None:
    app = _demo_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            rose_res = await client.post(
                "/api/chat",
                json={
                    "text": "How do I care for rose plants and stop black spots on leaves?",
                    "language": "en-IN",
                    "include_tts": False,
                },
            )
            assert rose_res.status_code == 200
            rose_data = rose_res.json()
            assert "Rose" in rose_data["detected_topic"]
            assert "sunlight" in rose_data["reply_text"].lower()
            assert len(rose_data["follow_up_questions"]) >= 1

            rose_followup = await client.post(
                "/api/chat",
                json={
                    "session_id": rose_data["session_id"],
                    "text": "Seeing black spots on leaves",
                    "language": "en-IN",
                    "include_tts": False,
                },
            )
            assert rose_followup.status_code == 200
            assert rose_followup.json()["detected_topic"] == "Rose - Fungal Leaf Care"

            veg_res = await client.post(
                "/api/chat",
                json={
                    "text": "నా కూరగాయల తోటలో వంకాయ మొక్కలకు పురుగు పట్టింది",
                    "language": "te-IN",
                    "include_tts": False,
                },
            )
            assert veg_res.status_code == 200
            veg_data = veg_res.json()
            assert "Vegetables" in veg_data["detected_topic"]
            assert len(veg_data["follow_up_questions"]) >= 1

            pest_res = await client.post(
                "/api/chat",
                json={
                    "text": "Leaves మీద white powder మరియు insects కనిపిస్తున్నాయి",
                    "language": "te-en",
                    "include_tts": False,
                },
            )
            assert pest_res.status_code == 200
            assert pest_res.json()["detected_topic"] == "Pest & Disease Control"

    asyncio.run(run())


def test_gemini_failure_falls_back_gracefully() -> None:
    settings = Settings(
        gemini_api_key="invalid-key-should-fallback",
        demo_mode=False,
        enable_gtts_demo_fallback=False,
    )
    app = create_app(settings)

    def broken_gemini(*args, **kwargs):
        raise RuntimeError("Simulated Gemini outage")

    app.state.assistant_service._generate_with_gemini = broken_gemini  # type: ignore[method-assign]
    app.state.speech_service._transcribe_with_gemini = broken_gemini  # type: ignore[method-assign]
    app.state.speech_service._synthesize_with_gemini = broken_gemini  # type: ignore[method-assign]

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.post(
                "/api/voice-turn",
                files={"audio": ("sample.webm", b"RIFF....WEBM", "audio/webm")},
                data={
                    "language": "en-IN",
                    "browser_transcript": "My rose buds are dropping before blooming",
                    "include_tts": "true",
                },
            )
            assert res.status_code == 200
            payload = res.json()
            assert payload["assistant_mode"] == "demo"
            assert payload["transcription_mode"] == "browser_speech"
            assert payload["tts_mode"] == "browser"
            assert "Rose" in payload["detected_topic"]
            assert len(payload["reply_text"]) > 20

    asyncio.run(run())


def test_multi_turn_agricultural_followup_in_demo_mode() -> None:
    app = _demo_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            turn1 = await client.post(
                "/api/chat",
                json={
                    "text": "Naa paddy crop lo leaves yellow ga avuthunnayi",
                    "language": "te-en",
                    "include_tts": True,
                },
            )
            assert turn1.status_code == 200
            data1 = turn1.json()
            assert data1["assistant_mode"] == "demo"
            assert data1["detected_topic"] == "Paddy - Leaf Yellowing"
            assert len(data1["follow_up_questions"]) >= 1
            assert data1["tts_mode"] == "browser"
            assert data1["tts_language"] == "te-IN"
            session_id = data1["session_id"]

            turn2 = await client.post(
                "/api/chat",
                json={
                    "session_id": session_id,
                    "text": "కింది lower leaves yellow గా ఉన్నాయి, 25 days అయింది",
                    "language": "te-en",
                    "include_tts": False,
                },
            )
            assert turn2.status_code == 200
            data2 = turn2.json()
            assert data2["detected_topic"] == "Paddy - Nitrogen Assessment"
            assert len(data2["history"]) == 4

            history_res = await client.get(f"/api/sessions/{session_id}")
            assert history_res.status_code == 200
            assert len(history_res.json()["messages"]) == 4

            clear_res = await client.delete(f"/api/sessions/{session_id}")
            assert clear_res.status_code == 200
            cleared_hist = await client.get(f"/api/sessions/{session_id}")
            assert cleared_hist.json()["messages"] == []

    asyncio.run(run())


def test_voice_turn_with_browser_transcript_and_safe_failure() -> None:
    app = _demo_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res_hint = await client.post(
                "/api/voice-turn",
                files={"audio": ("sample.webm", b"RIFF....WEBM", "audio/webm")},
                data={
                    "language": "te-IN",
                    "browser_transcript": "మిర్చి తోటలో ఆకులు ముడత పడుతున్నాయి",
                    "include_tts": "true",
                },
            )
            assert res_hint.status_code == 200
            payload_hint = res_hint.json()
            assert payload_hint["transcript"] == "మిర్చి తోటలో ఆకులు ముడత పడుతున్నాయి"
            assert payload_hint["transcription_mode"] == "browser_speech"
            assert payload_hint["detected_topic"] == "Chilli - Leaf Curl & Pests"
            assert payload_hint["tts_language"] == "te-IN"
            assert len(payload_hint["references"]) >= 1
            assert payload_hint["references"][0]["source"] == "PJTSAU"

            # Without browser transcript or Gemini STT, backend must NOT fabricate a farmer question
            res_fail = await client.post(
                "/api/voice-turn",
                files={"audio": ("sample.webm", b"0123456789abcdef", "audio/webm")},
                data={
                    "language": "en-IN",
                    "include_tts": "true",
                },
            )
            assert res_fail.status_code == 422

            empty_res = await client.post(
                "/api/voice-turn",
                files={"audio": ("empty.webm", b"", "audio/webm")},
                data={"language": "te-en"},
            )
            assert empty_res.status_code == 400

            oversized_audio = b"0" * (10 * 1024 * 1024 + 1)
            big_res = await client.post(
                "/api/voice-turn",
                files={"audio": ("long.webm", oversized_audio, "audio/webm")},
                data={"language": "en-IN"},
            )
            assert big_res.status_code == 400
            assert "10 MB" in big_res.json()["detail"]

    asyncio.run(run())


def test_photo_turn_demo_limitation_and_references() -> None:
    app = _demo_app()
    tiny_png = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
    )

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res_photo = await client.post(
                "/api/photo-turn",
                files={"image": ("leaf.png", tiny_png, "image/png")},
                data={
                    "text": "My paddy leaves have yellow spots",
                    "language": "en-IN",
                    "include_tts": "false",
                },
            )
            assert res_photo.status_code == 200
            data = res_photo.json()
            assert data["assistant_mode"] == "demo"
            assert "DEMO Mode" in data["reply_text"]
            assert data["history"][0]["has_image"] is True
            assert len(data["references"]) >= 1

            res_bad_mime = await client.post(
                "/api/photo-turn",
                files={"image": ("notes.txt", b"hello", "text/plain")},
                data={"text": "check", "language": "en-IN"},
            )
            assert res_bad_mime.status_code == 400

            res_unrelated = await client.post(
                "/api/chat",
                json={"text": "hello", "language": "en-IN", "include_tts": False},
            )
            assert res_unrelated.status_code == 200
            assert res_unrelated.json()["references"] == []

    asyncio.run(run())


def test_tts_and_validation_errors() -> None:
    app = _demo_app()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.post(
                "/api/tts",
                json={
                    "text": "మీ పంట వివరాలు చెప్పండి",
                    "language": "te-en",
                },
            )
            assert res.status_code == 200
            body = res.json()
            assert body["tts_language"] == "te-IN"
            assert body["tts_mode"] == "browser"

            bad_chat = await client.post(
                "/api/chat",
                json={"text": "   ", "language": "en-IN"},
            )
            assert bad_chat.status_code == 400

    asyncio.run(run())


def test_consistent_voice_policy_and_session_restore() -> None:
    app = _demo_app()
    assert app.state.speech_service._resolve_gemini_tts_voice("te-IN") == "te-in-advisor-1"
    assert app.state.speech_service._resolve_gemini_tts_voice("en-IN") == "en-in-advisor-2"

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            tts_te = await client.post(
                "/api/tts",
                json={"text": "నమస్కారం రైతన్నా", "language": "te-IN"},
            )
            assert tts_te.status_code == 200
            assert tts_te.json()["tts_voice"] == "browser-female"

            tts_en = await client.post(
                "/api/tts",
                json={"text": "Hello farmer", "language": "en-IN"},
            )
            assert tts_en.status_code == 200
            assert tts_en.json()["tts_voice"] == "browser-female"

            # Simulate restoring a saved conversation after server restart
            restore_res = await client.post(
                "/api/sessions/saved123/restore",
                json={
                    "language": "te-IN",
                    "messages": [
                        {
                            "id": "u1",
                            "role": "user",
                            "text": "నా వరి ఆకులు పసుపుగా ఉన్నాయి",
                            "language": "te-IN",
                            "timestamp": "2026-11-28T10:00:00Z",
                            "source": "voice",
                        },
                        {
                            "id": "a1",
                            "role": "assistant",
                            "text": "కింది ఆకులు పసుపుగా ఉన్నాయా లేక పై ఆకులా?",
                            "language": "te-IN",
                            "timestamp": "2026-11-28T10:00:02Z",
                            "source": "voice",
                        },
                    ],
                },
            )
            assert restore_res.status_code == 200
            restored = restore_res.json()
            assert restored["session_id"] == "saved123"
            assert restored["language"] == "te-IN"
            assert [m["id"] for m in restored["messages"]] == ["u1", "a1"]

            followup_res = await client.post(
                "/api/chat",
                json={
                    "session_id": "saved123",
                    "text": "కింది ఆకులు",
                    "language": "te-IN",
                    "include_tts": False,
                },
            )
            assert followup_res.status_code == 200
            assert len(followup_res.json()["history"]) == 4

    asyncio.run(run())


def _make_gemini_app(fake_create):
    settings = Settings(
        gemini_api_key="test-fake-key-for-unit-test",
        demo_mode=False,
        gemini_chat_model="gemini-3.5-flash-lite",
        gemini_fallback_chat_model="gemini-3.1-flash-lite",
        gemini_tertiary_chat_model="gemini-3.6-flash",
        router_url="",
        enable_gtts_demo_fallback=False,
    )
    app = create_app(settings)

    class _FakeInteractions:
        def create(self, **kwargs):
            return fake_create(**kwargs)

    class _FakeClient:
        interactions = _FakeInteractions()

    app.state.assistant_service._client = _FakeClient()
    return app


def test_gemini_503_retries_and_falls_back_to_secondary_model(monkeypatch) -> None:
    import app.services.ai_assistant as ai_mod

    monkeypatch.setattr(ai_mod.time, "sleep", lambda *_: None)
    calls: list[tuple[str, float]] = []

    def fake_create(**kwargs):
        model = kwargs["model"]
        calls.append((model, kwargs["timeout"]))
        if model == "gemini-3.5-flash-lite":
            raise RuntimeError("Error code: 503 - service_unavailable")
        return type(
            "Resp",
            (),
            {
                "output_text": '{"reply_text": "Urea supplies 46% nitrogen for leaf growth; DAP supplies 18% N and 46% P2O5 for roots.", "detected_topic": "Urea vs DAP"}'
            },
        )()

    app = _make_gemini_app(fake_create)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.post(
                "/api/chat",
                json={"text": "What is the difference between urea and DAP?", "language": "en-IN", "include_tts": False},
            )
            assert res.status_code == 200
            data = res.json()
            assert data["assistant_mode"] == "gemini"
            assert data["fallback_reason"] is None
            assert "46%" in data["reply_text"]
            assert sum(model == "gemini-3.5-flash-lite" for model, _ in calls) == 2
            secondary_timeout = next(
                timeout for model, timeout in calls if model == "gemini-3.1-flash-lite"
            )
            assert secondary_timeout >= 5.0

    asyncio.run(run())


def test_gemini_all_models_fail_and_non_retryable_errors(monkeypatch) -> None:
    import app.services.ai_assistant as ai_mod

    monkeypatch.setattr(ai_mod.time, "sleep", lambda *_: None)

    # 1. All models return 503 -> clean Demo fallback with fallback_reason
    all_503_calls: list[str] = []

    def all_503(**kwargs):
        all_503_calls.append(kwargs["model"])
        raise RuntimeError("Error code: 503 - service_unavailable")

    app_503 = _make_gemini_app(all_503)

    # 2. Invalid API key (401) -> fails fast without retrying or calling secondary models
    auth_calls: list[str] = []

    def invalid_key(**kwargs):
        auth_calls.append(kwargs["model"])
        raise RuntimeError("Error code: 401 - API_KEY_INVALID")

    app_auth = _make_gemini_app(invalid_key)

    # 3. Permission denied (403) -> fails fast without retrying
    perm_calls: list[str] = []

    def perm_denied(**kwargs):
        perm_calls.append(kwargs["model"])
        raise RuntimeError("Error code: 403 - permission_denied")

    app_perm = _make_gemini_app(perm_denied)

    # 4. Daily quota exhausted (429 per day) -> does not retry same model 3 times
    quota_calls: list[str] = []

    def daily_quota(**kwargs):
        quota_calls.append(kwargs["model"])
        raise RuntimeError("Error code: 429 - Rate limit exceeded (limit: 10 requests per day)")

    app_quota = _make_gemini_app(daily_quota)

    async def run() -> None:
        for app_inst, expected_reason in (
            (app_503, "gemini_transient_upstream"),
            (app_auth, "gemini_auth_or_permission"),
            (app_perm, "gemini_auth_or_permission"),
            (app_quota, "gemini_daily_quota_exhausted"),
        ):
            transport = httpx.ASGITransport(app=app_inst)
            async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
                res = await client.post(
                    "/api/chat",
                    json={"text": "Can I spray pesticides tomorrow if it rains?", "language": "en-IN", "include_tts": False},
                )
                assert res.status_code == 200
                body = res.json()
                assert body["assistant_mode"] == "demo"
                assert body["fallback_reason"] == expected_reason
                assert "postpone" in body["reply_text"].lower()

        assert len(auth_calls) == 1
        assert len(perm_calls) == 1
        assert quota_calls == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3.6-flash"]

    asyncio.run(run())
    assert all_503_calls == [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.6-flash",
        "gemini-3.6-flash",
    ]


def test_telugu_json_parsing_and_truncated_json_recovery() -> None:
    from app.services.ai_assistant import _parse_gemini_response

    # Valid Telugu JSON
    valid_te = '{"reply_text": "పంట మార్పిడి అంటే ఒకే నేలలో వరుసగా వేర్వేరు పంటలు వేయడం.", "detected_topic": "Crop Rotation"}'
    parsed_valid = _parse_gemini_response(valid_te)
    assert parsed_valid is not None
    assert "పంట మార్పిడి" in parsed_valid[0]
    assert parsed_valid[1] == "Crop Rotation"

    # Truncated JSON mid-string -> recovers clean Telugu text without raw braces
    truncated = '{"reply_text": "పంట మార్పిడి వల్ల నేల సారం పెరుగుతుంది మరియు పురుగుల సమస్య తగ్గుతుంది'
    parsed_trunc = _parse_gemini_response(truncated)
    assert parsed_trunc is not None
    assert parsed_trunc[0].startswith("పంట మార్పిడి")
    assert "{" not in parsed_trunc[0]
    assert '"reply_text"' not in parsed_trunc[0]

    # Unrecoverably broken JSON -> returns None instead of leaking broken JSON
    assert _parse_gemini_response('{"detected_topic": "Test"') is None


def test_agricultural_questions_context_and_no_crop_hijacking() -> None:
    from app.services.ai_assistant import _build_interaction_steps
    from app.services.session_store import ConversationSession
    from app.models import MessageRecord

    # 1. Verify 10-message role-based context & photo marker preservation
    session = ConversationSession(session_id="ctx1", language="en-IN")
    for idx in range(12):
        session.messages.append(
            MessageRecord(
                id=f"u{idx}",
                role="user",
                text=f"User turn {idx}",
                language="en-IN",
                timestamp="2026-11-28T10:00:00Z",
                source="photo" if idx == 10 else "text",
                has_image=(idx == 10),
            )
        )
        session.messages.append(
            MessageRecord(
                id=f"a{idx}",
                role="assistant",
                text=f"Assistant turn {idx}",
                language="en-IN",
                timestamp="2026-11-28T10:00:01Z",
            )
        )
    steps = _build_interaction_steps(session, "Follow up question", "en-IN")
    # Last 10 historical messages + current prompt => 11 alternating steps
    assert len(steps) == 11
    assert any("[Farmer attached a crop photo in this message]" in s["content"][0]["text"] for s in steps)

    # 2. Verify agricultural prompts via Gemini (mocked adaptive responses) & Demo non-hijacking
    def adaptive_create(**kwargs):
        last_text = kwargs["input"][-1]["content"][0]["text"].lower()
        if "tomato yield" in last_text:
            return type("R", (), {"output_text": '{"reply_text": "Improve tomato yield by staking plants, mulching, regular morning drip watering, and balanced NPK with boron.", "detected_topic": "Tomato Yield"}'})()
        if "white insects" in last_text:
            return type("R", (), {"output_text": '{"reply_text": "White insects under chilli leaves may be whiteflies or aphids. Place yellow sticky traps, try evening neem oil spray, and confirm any insecticide with your local RBK.", "detected_topic": "Chilli White Insects"}'})()
        if "half an acre" in last_text:
            return type("R", (), {"output_text": '{"reply_text": "For 0.5 acre paddy (assuming irrigated medium duration): Stage 1 nursery seed prep, Stage 2 transplanting at 20x15 cm spacing, Stage 3 split nitrogen, Stage 4 water management.", "detected_topic": "Half-Acre Paddy Plan"}'})()
        return type("R", (), {"output_text": '{"reply_text": "Default advisory reply.", "detected_topic": "Advisory"}'})()

    gemini_app = _make_gemini_app(adaptive_create)
    demo_app = _demo_app()

    async def run() -> None:
        # Adaptive Gemini answers
        t_gem = httpx.ASGITransport(app=gemini_app)
        async with httpx.AsyncClient(transport=t_gem, base_url="http://testserver") as cg:
            for q, expected in (
                ("How can I improve tomato yield?", "staking"),
                ("My chilli crop has white insects underneath the leaves. What should I do?", "sticky traps"),
                ("I am a farmer with half an acre. Help me plan my paddy cultivation.", "0.5 acre"),
            ):
                r = await cg.post("/api/chat", json={"text": q, "language": "en-IN", "include_tts": False})
                assert r.status_code == 200
                assert r.json()["assistant_mode"] == "gemini"
                assert expected in r.json()["reply_text"].lower()

        # Demo fallback: paddy turn followed by Urea vs DAP & Rain/Spray must NOT be hijacked by paddy
        t_demo = httpx.ASGITransport(app=demo_app)
        async with httpx.AsyncClient(transport=t_demo, base_url="http://testserver") as cd:
            r1 = await cd.post(
                "/api/chat",
                json={"text": "Why are my paddy leaves turning yellow?", "language": "en-IN", "include_tts": False},
            )
            assert r1.status_code == 200
            sid = r1.json()["session_id"]

            r2 = await cd.post(
                "/api/chat",
                json={"session_id": sid, "text": "What is the difference between urea and DAP?", "language": "en-IN", "include_tts": False},
            )
            assert r2.status_code == 200
            assert r2.json()["detected_topic"] == "Urea vs DAP Comparison"
            assert "46% N" in r2.json()["reply_text"]

            r3 = await cd.post(
                "/api/chat",
                json={"session_id": sid, "text": "Can I spray pesticides tomorrow if it rains?", "language": "en-IN", "include_tts": False},
            )
            assert r3.status_code == 200
            assert r3.json()["detected_topic"] == "Rain & Spraying Safety"
            assert "postpone" in r3.json()["reply_text"].lower()

    asyncio.run(run())


def _make_tts_app(fake_create, *, enable_gtts: bool = True):
    settings = Settings(
        gemini_api_key="test-fake-key-for-unit-test",
        demo_mode=False,
        gemini_chat_model="gemini-3.5-flash-lite",
        gemini_tts_model="gemini-3.8-flash-lite-tts",
        enable_gtts_demo_fallback=enable_gtts,
    )
    app = create_app(settings)

    class _FakeInteractions:
        def create(self, **kwargs):
            return fake_create(**kwargs)

    class _FakeClient:
        interactions = _FakeInteractions()

    app.state.speech_service._client = _FakeClient()
    return app


def test_tts_endpoint_languages_and_gemini_audio() -> None:
    import base64

    fake_wav = b"RIFF\x24\x00\x00\x00WAVEfmt "
    calls: list[dict] = []

    def fake_create(**kwargs):
        calls.append(kwargs)
        encoded = base64.b64encode(fake_wav).decode("utf-8")
        return type(
            "R",
            (),
            {"output_audio": type("AudioOut", (), {"data": encoded})()},
        )()

    app = _make_tts_app(fake_create, enable_gtts=False)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            r_te = await client.post(
                "/api/tts",
                json={"text": "వరి ఆకులు పసుపు రంగులోకి మారడానికి కారణాలు.", "language": "te-IN"},
            )
            assert r_te.status_code == 200
            d_te = r_te.json()
            assert d_te["tts_mode"] == "gemini"
            assert d_te["tts_language"] == "te-IN"
            assert d_te["audio_mime_type"] == "audio/wav"
            assert base64.b64decode(d_te["audio_base64"]) == fake_wav

            r_en = await client.post(
                "/api/tts",
                json={"text": "Water paddy fields early in the morning.", "language": "en-IN"},
            )
            assert r_en.status_code == 200
            d_en = r_en.json()
            assert d_en["tts_mode"] == "gemini"
            assert d_en["tts_language"] == "en-IN"
            assert d_en["audio_mime_type"] == "audio/wav"

            r_tanglish_en = await client.post(
                "/api/tts",
                json={"text": "Mirchi lo whiteflies unte yellow sticky traps pettandi.", "language": "te-en"},
            )
            assert r_tanglish_en.status_code == 200
            assert r_tanglish_en.json()["tts_language"] == "en-IN"

            r_tanglish_te = await client.post(
                "/api/tts",
                json={"text": "మిర్చి పంటలో రసం పీల్చే పురుగులు ఉన్నప్పుడు వేప నూనె చల్లండి.", "language": "te-en"},
            )
            assert r_tanglish_te.status_code == 200
            assert r_tanglish_te.json()["tts_language"] == "te-IN"

            r_empty = await client.post(
                "/api/tts",
                json={"text": "   ", "language": "te-IN"},
            )
            assert r_empty.status_code == 200
            d_empty = r_empty.json()
            assert d_empty["tts_mode"] == "browser"
            assert d_empty["audio_base64"] is None
            assert d_empty["tts_fallback_reason"] == "empty_text"

    asyncio.run(run())
    assert len(calls) == 4


def test_tts_gtts_primary_native_telugu_and_gemini_secondary_cooldown(monkeypatch) -> None:
    import base64

    gemini_calls = 0
    gtts_calls: list[tuple[str, str]] = []

    def fake_create(**kwargs):
        nonlocal gemini_calls
        gemini_calls += 1
        raise RuntimeError(
            "Error code: 429 - {'error': {'code': 'too_many_requests', 'message': 'Quota exceeded: GenerateRequestsPerDayPerProjectPerModel-FreeTier, limit: 10 requests per day. Please retry in 21h43m12s'}}"
        )

    app = _make_tts_app(fake_create, enable_gtts=True)

    def fake_gtts(text: str, tts_language: str) -> bytes:
        gtts_calls.append((text, tts_language))
        return b"ID3FAKE_MP3_" + tts_language.encode("utf-8")

    monkeypatch.setattr(app.state.speech_service, "_synthesize_with_gtts", fake_gtts)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. With gTTS enabled, native Telugu & English use gTTS first without touching Gemini TTS
            r1 = await client.post(
                "/api/tts",
                json={"text": "వరి పంటకు యూరియా వేయాలి.", "language": "te-IN"},
            )
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["tts_mode"] == "gtts"
            assert d1["tts_language"] == "te-IN"
            assert d1["audio_mime_type"] == "audio/mpeg"
            assert d1["tts_fallback_reason"] is None
            assert base64.b64decode(d1["audio_base64"]).startswith(b"ID3FAKE_MP3_te-IN")
            assert gemini_calls == 0

            r2 = await client.post(
                "/api/tts",
                json={"text": "Apply balanced NPK fertilizer.", "language": "en-IN"},
            )
            assert r2.status_code == 200
            assert r2.json()["tts_mode"] == "gtts"
            assert r2.json()["tts_language"] == "en-IN"
            assert gemini_calls == 0

            # 2. If gTTS fails, secondary Gemini TTS runs; on 429 daily quota it enters cooldown
            def failing_gtts(text: str, tts_language: str) -> bytes:
                raise TimeoutError("gTTS network timeout")

            monkeypatch.setattr(app.state.speech_service, "_synthesize_with_gtts", failing_gtts)
            r3 = await client.post(
                "/api/tts",
                json={"text": "నమస్కారం రైతన్నా", "language": "te-IN"},
            )
            assert r3.status_code == 200
            d3 = r3.json()
            assert d3["tts_mode"] == "browser"
            assert "gemini_daily_quota_exhausted" in (d3["tts_fallback_reason"] or "")
            remaining_cooldown = (
                app.state.speech_service._gemini_tts_disabled_until - time.monotonic()
            )
            assert remaining_cooldown > 21 * 60 * 60 + 43 * 60 + 12

            r4 = await client.post(
                "/api/tts",
                json={"text": "మరొక ప్రశ్న", "language": "te-IN"},
            )
            assert r4.status_code == 200
            assert r4.json()["tts_mode"] == "browser"

    asyncio.run(run())
    assert len(gtts_calls) == 2
    assert gemini_calls == 1


def test_telugu_script_prompt_instructions() -> None:
    from app.services.ai_assistant import LANGUAGE_INSTRUCTIONS, SYSTEM_INSTRUCTION

    assert "తెలుగు లిపి" in SYSTEM_INSTRUCTION
    assert "2 short sentences max" in SYSTEM_INSTRUCTION
    assert "తెలుగు లిపి" in LANGUAGE_INSTRUCTIONS["te-en"]
    assert "తెలుగు లిపి" in LANGUAGE_INSTRUCTIONS["te-IN"]


def test_tts_gtts_failure_cooldown_and_browser_fallback(monkeypatch) -> None:
    gemini_calls = 0
    gtts_calls = 0

    def fake_create(**kwargs):
        nonlocal gemini_calls
        gemini_calls += 1
        raise RuntimeError(
            "429 too_many_requests Quota exceeded requests per day limit: 10"
        )

    app = _make_tts_app(fake_create, enable_gtts=True)

    def failing_gtts(text: str, tts_language: str) -> bytes:
        nonlocal gtts_calls
        gtts_calls += 1
        raise TimeoutError("gTTS network timeout")

    monkeypatch.setattr(app.state.speech_service, "_synthesize_with_gtts", failing_gtts)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            r1 = await client.post(
                "/api/tts",
                json={"text": "Check browser fallback", "language": "en-IN"},
            )
            assert r1.status_code == 200
            d1 = r1.json()
            assert d1["tts_mode"] == "browser"
            assert d1["tts_voice"] == "browser-female"
            assert d1["audio_base64"] is None
            assert "gemini_daily_quota_exhausted" in (d1["tts_fallback_reason"] or "")
            assert "gtts_TimeoutError" in (d1["tts_fallback_reason"] or "")

            # Immediately subsequent request skips both Gemini and gTTS during cooldown
            r2 = await client.post(
                "/api/tts",
                json={"text": "Second browser fallback", "language": "en-IN"},
            )
            assert r2.status_code == 200
            d2 = r2.json()
            assert d2["tts_mode"] == "browser"
            assert d2["audio_base64"] is None

    asyncio.run(run())
    assert gemini_calls == 1
    assert gtts_calls == 1


def test_semantic_router_cache_hit_and_timeout_fallback(monkeypatch) -> None:
    import app.services.ai_assistant as ai_mod

    router_requests: list[dict] = []
    gemini_calls: list[str] = []
    router_behavior = {"mode": "cache_hit"}

    class _FakeRouterResponse:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload

        def json(self) -> dict:
            return self._payload

    class _FakeAsyncRouterClient:
        def __init__(self, *args, **kwargs) -> None:
            self.timeout = kwargs.get("timeout")

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url: str, json: dict | None = None):
            router_requests.append({"url": url, "json": json, "timeout": self.timeout})
            if router_behavior["mode"] == "timeout":
                raise httpx.ReadTimeout("Simulated Render cold-start timeout")
            if router_behavior["mode"] == "miss":
                return _FakeRouterResponse(
                    200,
                    {
                        "response": "Apply balanced NPK and avoid overwatering.",
                        "cache_hit": False,
                        "model_used": "gemini-3.1-flash-lite",
                        "latency_ms": 285.0,
                    },
                )
            return _FakeRouterResponse(
                200,
                {
                    "response": "Spray neem oil (1500 ppm) in the evening to control whiteflies.",
                    "cache_hit": True,
                    "model_used": "semantic-cache",
                    "latency_ms": 42.4,
                },
            )

    real_async_client = httpx.AsyncClient

    class _RoutingAsyncClient:
        def __new__(cls, *args, **kwargs):
            if "transport" in kwargs:
                return real_async_client(*args, **kwargs)
            return _FakeAsyncRouterClient(*args, **kwargs)

    monkeypatch.setattr(ai_mod.httpx, "AsyncClient", _RoutingAsyncClient)

    def fake_gemini_create(**kwargs):
        gemini_calls.append(kwargs["model"])
        return type(
            "R",
            (),
            {
                "output_text": '{"reply_text": "Gemini fallback answer: inspect lower leaf surface and consult local RBK.", "detected_topic": "Pest Inspection"}'
            },
        )()

    settings = Settings(
        gemini_api_key="test-fake-key-for-unit-test",
        demo_mode=False,
        gemini_chat_model="gemini-3.5-flash-lite",
        gemini_fallback_chat_model="gemini-3.1-flash-lite",
        gemini_tertiary_chat_model="gemini-3.6-flash",
        router_url="https://semantic-cache-router.onrender.com/ask",
        router_timeout_seconds=1.0,
        enable_gtts_demo_fallback=False,
    )
    default_settings = Settings(_env_file=None)
    assert default_settings.router_timeout_seconds == 1.0
    assert default_settings.gemini_chat_model == "gemini-2.5-flash"
    assert default_settings.gemini_fallback_chat_model == "gemini-2.0-flash"
    assert default_settings.gemini_timeout_seconds == 6.0
    app = create_app(settings)

    class _FakeInteractions:
        def create(self, **kwargs):
            return fake_gemini_create(**kwargs)

    class _FakeClient:
        interactions = _FakeInteractions()

    app.state.assistant_service._client = _FakeClient()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Cache hit from router -> returns router answer + telemetry without calling Gemini
            router_behavior["mode"] = "cache_hit"
            r_hit = await client.post(
                "/api/chat",
                json={"text": "How to control whiteflies in chilli?", "language": "en-IN", "include_tts": False},
            )
            assert r_hit.status_code == 200
            d_hit = r_hit.json()
            assert d_hit["assistant_mode"] == "gemini"
            assert "neem oil" in d_hit["reply_text"]
            assert d_hit["router_telemetry"] == {
                "cache_hit": True,
                "model_used": "semantic-cache",
                "latency_ms": 42.4,
            }
            assert d_hit["history"][-1]["router_telemetry"] == d_hit["router_telemetry"]
            assert len(gemini_calls) == 0

            # 2. Router miss -> returns router answer + Smart Routed telemetry
            router_behavior["mode"] = "miss"
            r_miss = await client.post(
                "/api/chat",
                json={"text": "How to prevent root rot in tomato?", "language": "en-IN", "include_tts": False},
            )
            assert r_miss.status_code == 200
            d_miss = r_miss.json()
            assert d_miss["router_telemetry"]["cache_hit"] is False
            assert d_miss["router_telemetry"]["model_used"] == "gemini-3.1-flash-lite"
            assert len(gemini_calls) == 0

            # 3. Router timeout -> seamlessly falls back to Gemini cascade
            router_behavior["mode"] = "timeout"
            r_timeout = await client.post(
                "/api/chat",
                json={"text": "My paddy leaves have brown spots", "language": "en-IN", "include_tts": False},
            )
            assert r_timeout.status_code == 200
            d_timeout = r_timeout.json()
            assert d_timeout["assistant_mode"] == "gemini"
            assert d_timeout["router_telemetry"] is None
            assert "Gemini fallback answer" in d_timeout["reply_text"]
            assert gemini_calls == ["gemini-3.5-flash-lite"]

            # 4. Crop photo upload -> skips router completely and uses Gemini directly
            r_photo = await client.post(
                "/api/photo-turn",
                data={"text": "What disease is on this leaf?", "language": "en-IN", "include_tts": "false"},
                files={"image": ("leaf.jpg", b"\xff\xd8\xff\xe0FAKEJPEG", "image/jpeg")},
            )
            assert r_photo.status_code == 200
            d_photo = r_photo.json()
            assert d_photo["router_telemetry"] is None
            assert gemini_calls == ["gemini-3.5-flash-lite", "gemini-3.5-flash-lite"]

    asyncio.run(run())
    assert len(router_requests) == 3
    assert router_requests[0]["url"] == "https://semantic-cache-router.onrender.com/ask"
    assert "2 short" in router_requests[0]["json"]["prompt"]
    assert "How to control whiteflies in chilli?" in router_requests[0]["json"]["prompt"]
    assert router_requests[0]["timeout"] == 1.0
