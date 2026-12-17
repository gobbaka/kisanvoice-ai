"""Closed-loop crop diagnosis, SQLite case tracking, outcome escalation, and health tests."""

import asyncio
from datetime import datetime, timedelta, timezone
import sys
from pathlib import Path

import httpx

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
for path in (str(ROOT_DIR), str(BACKEND_DIR)):
    if path not in sys.path:
        sys.path.insert(0, path)

from app.config import Settings
from app.main import create_app


def _closed_loop_demo_app(tmp_path: Path):
    settings = Settings(
        gemini_api_key="",
        demo_mode=True,
        enable_gtts_demo_fallback=False,
        sqlite_db_path=str(tmp_path / "kisanvoice_test.db"),
    )
    return create_app(settings)


def test_root_entrypoints_and_layered_service_imports() -> None:
    import main as root_main
    from services.advisory_verifier import AdvisoryVerifier
    from services.case_tracker import CaseTracker
    from services.diagnosis_service import DiagnosisService

    assert root_main.app is not None
    assert AdvisoryVerifier is not None
    assert CaseTracker is not None
    assert DiagnosisService is not None


def test_health_endpoint_reports_sqlite_mode_and_case_count(tmp_path: Path) -> None:
    app = _closed_loop_demo_app(tmp_path)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            res = await client.get("/api/health")
            assert res.status_code == 200
            data = res.json()
            assert data["status"] == "ok"
            assert data["mode"] == "demo"
            assert data["gemini_mode"] == "Demo"
            assert data["db_status"] == "connected"
            assert data["total_tracked_cases"] == 0

    asyncio.run(run())


def test_closed_loop_diagnose_cases_and_outcome_escalation(tmp_path: Path) -> None:
    app = _closed_loop_demo_app(tmp_path)
    expected_year = datetime.now(timezone.utc).year
    expected_followup = (datetime.now(timezone.utc) + timedelta(days=5)).date().isoformat()

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # 1. Diagnose Chilli issue in Demo fallback -> creates Case ID & 3 verified steps
            diag_res = await client.post(
                "/api/diagnose",
                json={
                    "query": "My chilli leaves are curling with white insects underneath",
                    "language": "en-IN",
                },
            )
            assert diag_res.status_code == 200
            diag = diag_res.json()
            assert diag["case_id"] == f"KV-{expected_year}-001"
            assert diag["status"] == "Awaiting Follow-up"
            assert diag["followup_due_date"] == expected_followup
            assert diag["crop"] == "Chilli"
            assert diag["assistant_mode"] == "demo"
            assert len(diag["treatment_steps"]) == 3
            assert "ICAR" in diag["verification_tag"] or "RBK" in diag["verification_tag"]
            assert diag["safe_dosage"]
            assert diag["safety_precautions"]
            assert diag["tts_language"] == "en-IN"
            assert len(diag["tts_summary"]) > 10
            assert len(diag["tts_summary"]) <= 260

            # 2. Second diagnosis in Telugu (Paddy) with photo upload -> creates KV-YYYY-002
            tiny_png = (
                b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
                b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
            )
            diag_res_2 = await client.post(
                "/api/diagnose",
                data={
                    "query": "వరి ఆకులు పసుపు రంగులోకి మారుతున్నాయి",
                    "language": "te-IN",
                },
                files={"image": ("paddy.png", tiny_png, "image/png")},
            )
            assert diag_res_2.status_code == 200
            diag2 = diag_res_2.json()
            assert diag2["case_id"] == f"KV-{expected_year}-002"
            assert diag2["crop"] == "Paddy"
            assert diag2["case"]["has_image"] is True
            assert diag2["tts_language"] == "te-IN"
            assert len(diag2["treatment_steps"]) == 3

            # 3. GET /api/cases returns both persisted cases + initial metrics
            cases_res = await client.get("/api/cases")
            assert cases_res.status_code == 200
            cases_payload = cases_res.json()
            assert len(cases_payload["cases"]) == 2
            assert cases_payload["cases"][0]["case_id"] == diag2["case_id"]
            assert cases_payload["metrics"]["total_cases_diagnosed"] == 2
            assert cases_payload["metrics"]["awaiting_followup_cases"] == 2
            assert cases_payload["metrics"]["recovery_success_rate"] == 0.0

            # 4. Record 'not_worked' outcome on KV-YYYY-001 -> automatic second-line escalation
            out1_res = await client.post(
                f"/api/cases/{diag['case_id']}/outcome",
                json={
                    "outcome": "not_worked",
                    "farmer_notes": "New top leaves are still curling after neem spray",
                },
            )
            assert out1_res.status_code == 200
            out1 = out1_res.json()
            assert out1["case"]["status"] == "Needs Escalation"
            assert out1["case"]["outcome"] == "not_worked"
            assert out1["case"]["officer_consultation_flagged"] is True
            assert "RBK" in out1["case"]["second_line_advice"] or "KVK" in out1["case"]["second_line_advice"]
            assert "New top leaves are still curling" in out1["case"]["second_line_advice"]
            assert out1["metrics"]["escalated_cases"] == 1
            assert out1["metrics"]["recovery_success_rate"] == 0.0

            # 5. Record 'worked' outcome on KV-YYYY-002 -> updates status and Recovery Success Rate %
            out2_res = await client.post(
                f"/api/cases/{diag2['case_id']}/outcome",
                json={
                    "outcome": "worked",
                    "farmer_notes": "పసుపు రంగు తగ్గి ఆకులు పచ్చగా వచ్చాయి",
                },
            )
            assert out2_res.status_code == 200
            out2 = out2_res.json()
            assert out2["case"]["status"] == "Worked"
            assert out2["case"]["officer_consultation_flagged"] is False
            assert out2["metrics"]["total_cases_diagnosed"] == 2
            assert out2["metrics"]["worked_cases"] == 1
            assert out2["metrics"]["escalated_cases"] == 1
            assert out2["metrics"]["outcomes_recorded"] == 2
            assert out2["metrics"]["recovery_success_rate"] == 50.0

            # 6. Unknown Case ID -> 404
            missing_res = await client.post(
                "/api/cases/KV-9999-999/outcome",
                json={"outcome": "worked"},
            )
            assert missing_res.status_code == 404

            # 7. Health endpoint reflects updated tracked cases count
            health_res = await client.get("/api/health")
            assert health_res.status_code == 200
            assert health_res.json()["total_tracked_cases"] == 2

    asyncio.run(run())


def test_tts_endpoint_recovers_gracefully_without_500(tmp_path: Path, monkeypatch) -> None:
    app = _closed_loop_demo_app(tmp_path)

    async def boom(*args, **kwargs):
        raise RuntimeError("Simulated TTS failure")

    monkeypatch.setattr(app.state.speech_service, "synthesize_speech", boom)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            r_te = await client.post(
                "/api/tts",
                json={"text": "వరి ఆకులు పసుపుగా ఉన్నాయి", "language": "te-IN"},
            )
            assert r_te.status_code == 200
            d_te = r_te.json()
            assert d_te["tts_mode"] == "browser"
            assert d_te["tts_language"] == "te-IN"
            assert "tts_error:RuntimeError" in (d_te["tts_fallback_reason"] or "")

            r_en = await client.post(
                "/api/tts",
                json={"text": "Apply balanced NPK fertilizer.", "language": "en-IN"},
            )
            assert r_en.status_code == 200
            assert r_en.json()["tts_mode"] == "browser"
            assert r_en.json()["tts_language"] == "en-IN"

    asyncio.run(run())


def test_empty_gemini_key_has_no_fallback_error_and_safe_tts(tmp_path: Path) -> None:
    settings = Settings(
        gemini_api_key="",
        demo_mode=False,
        router_url="",
        enable_gtts_demo_fallback=False,
        sqlite_db_path=str(tmp_path / "kisanvoice_empty_key.db"),
    )
    app = create_app(settings)

    async def run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            diag_res = await client.post(
                "/api/diagnose",
                json={"query": "My paddy leaves are turning yellow", "language": "te-en"},
            )
            assert diag_res.status_code == 200
            diag = diag_res.json()
            assert diag["assistant_mode"] == "demo"
            assert diag["fallback_reason"] is None

            tts_te = await client.post(
                "/api/tts",
                json={"text": "వరి ఆకులు పసుపుగా ఉన్నాయి", "language": "te-IN"},
            )
            assert tts_te.status_code == 200
            assert tts_te.json()["tts_mode"] == "browser"
            assert tts_te.json()["tts_language"] == "te-IN"

            tts_en = await client.post(
                "/api/tts",
                json={"text": "Drain standing water for 24 hours.", "language": "en-IN"},
            )
            assert tts_en.status_code == 200
            assert tts_en.json()["tts_mode"] == "browser"
            assert tts_en.json()["tts_language"] == "en-IN"

    asyncio.run(run())
