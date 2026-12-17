"""SQLite-backed closed-loop case tracker for farmer diagnoses and treatment outcomes."""

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from threading import Lock

from app.models import (
    AssistantMode,
    CaseOutcome,
    CaseRecord,
    CaseStatus,
    ImpactMetrics,
    LanguageCode,
)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CaseTracker:
    """Persists diagnosed cases, 5-day follow-up reminders, outcomes, and impact metrics in SQLite."""

    def __init__(self, db_path: str | Path = "kisanvoice.db") -> None:
        self._db_path = str(db_path)
        if self._db_path != ":memory:":
            Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._conn = sqlite3.connect(self._db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self._lock:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS cases (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    case_id TEXT UNIQUE NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    followup_due_date TEXT NOT NULL,
                    language TEXT NOT NULL,
                    crop TEXT NOT NULL,
                    symptom_query TEXT NOT NULL,
                    diagnosis_summary TEXT NOT NULL,
                    detected_topic TEXT NOT NULL,
                    tts_summary TEXT NOT NULL,
                    treatment_steps_json TEXT NOT NULL,
                    safe_dosage TEXT NOT NULL,
                    safety_precautions TEXT NOT NULL,
                    verification_tag TEXT NOT NULL,
                    verified_source TEXT NOT NULL,
                    assistant_mode TEXT NOT NULL,
                    has_image INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'Awaiting Follow-up',
                    outcome TEXT,
                    farmer_notes TEXT NOT NULL DEFAULT '',
                    second_line_advice TEXT,
                    officer_consultation_flagged INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            self._conn.commit()

    def check_health(self) -> str:
        """Verify SQLite connection responsiveness."""
        with self._lock:
            self._conn.execute("SELECT 1").fetchone()
        return "connected"

    def _row_to_record(self, row: sqlite3.Row) -> CaseRecord:
        try:
            steps = json.loads(row["treatment_steps_json"])
            if not isinstance(steps, list):
                steps = []
        except Exception:
            steps = []

        return CaseRecord(
            case_id=row["case_id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            followup_due_date=row["followup_due_date"],
            language=row["language"],
            crop=row["crop"],
            symptom_query=row["symptom_query"],
            diagnosis_summary=row["diagnosis_summary"],
            detected_topic=row["detected_topic"],
            tts_summary=row["tts_summary"],
            treatment_steps=[str(s) for s in steps],
            safe_dosage=row["safe_dosage"],
            safety_precautions=row["safety_precautions"],
            verification_tag=row["verification_tag"],
            verified_source=row["verified_source"],
            assistant_mode=row["assistant_mode"],
            has_image=bool(row["has_image"]),
            status=row["status"],
            outcome=row["outcome"],
            farmer_notes=row["farmer_notes"] or "",
            second_line_advice=row["second_line_advice"],
            officer_consultation_flagged=bool(row["officer_consultation_flagged"]),
        )

    def create_case(
        self,
        *,
        language: LanguageCode,
        crop: str,
        symptom_query: str,
        diagnosis_summary: str,
        detected_topic: str,
        tts_summary: str,
        treatment_steps: list[str],
        safe_dosage: str,
        safety_precautions: str,
        verification_tag: str,
        verified_source: str,
        assistant_mode: AssistantMode,
        has_image: bool = False,
    ) -> CaseRecord:
        """Create and persist a new tracked crop advisory case with a 5-day follow-up date."""
        now = _utc_now()
        now_iso = now.isoformat()
        followup_due = (now + timedelta(days=5)).date().isoformat()
        year = now.year

        with self._lock:
            cur = self._conn.execute("SELECT COALESCE(MAX(seq), 0) + 1 AS next_seq FROM cases")
            next_seq = int(cur.fetchone()["next_seq"])
            case_id = f"KV-{year}-{next_seq:03d}"

            self._conn.execute(
                """
                INSERT INTO cases (
                    case_id, created_at, updated_at, followup_due_date, language, crop,
                    symptom_query, diagnosis_summary, detected_topic, tts_summary,
                    treatment_steps_json, safe_dosage, safety_precautions,
                    verification_tag, verified_source, assistant_mode, has_image,
                    status, outcome, farmer_notes, second_line_advice, officer_consultation_flagged
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    case_id,
                    now_iso,
                    now_iso,
                    followup_due,
                    language,
                    crop,
                    symptom_query,
                    diagnosis_summary,
                    detected_topic,
                    tts_summary,
                    json.dumps(treatment_steps, ensure_ascii=False),
                    safe_dosage,
                    safety_precautions,
                    verification_tag,
                    verified_source,
                    assistant_mode,
                    int(bool(has_image)),
                    "Awaiting Follow-up",
                    None,
                    "",
                    None,
                    0,
                ),
            )
            self._conn.commit()
            row = self._conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
        return self._row_to_record(row)

    def get_case(self, case_id: str) -> CaseRecord | None:
        """Return a single tracked case by case_id, or None if not found."""
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
        return self._row_to_record(row) if row is not None else None

    def list_cases(self) -> list[CaseRecord]:
        """Return all tracked cases newest-first."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM cases ORDER BY seq DESC"
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def record_outcome(
        self,
        *,
        case_id: str,
        outcome: CaseOutcome,
        farmer_notes: str = "",
        second_line_advice: str | None = None,
    ) -> CaseRecord | None:
        """Update a tracked case with farmer-reported treatment outcome and escalation state."""
        new_status: CaseStatus = "Worked" if outcome == "worked" else "Needs Escalation"
        flagged = 1 if outcome in ("partial", "not_worked") else 0
        now_iso = _utc_now().isoformat()

        with self._lock:
            existing = self._conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
            if existing is None:
                return None

            self._conn.execute(
                """
                UPDATE cases
                SET status = ?, outcome = ?, farmer_notes = ?,
                    second_line_advice = ?, officer_consultation_flagged = ?, updated_at = ?
                WHERE case_id = ?
                """,
                (
                    new_status,
                    outcome,
                    farmer_notes.strip(),
                    second_line_advice,
                    flagged,
                    now_iso,
                    case_id,
                ),
            )
            self._conn.commit()
            updated = self._conn.execute(
                "SELECT * FROM cases WHERE case_id = ?", (case_id,)
            ).fetchone()
        return self._row_to_record(updated)

    def get_metrics(self) -> ImpactMetrics:
        """Compute live impact metrics from persisted cases."""
        with self._lock:
            row = self._conn.execute(
                """
                SELECT
                    COUNT(*) AS total_cases,
                    SUM(CASE WHEN verification_tag != '' THEN 1 ELSE 0 END) AS verified_cases,
                    SUM(CASE WHEN outcome IS NOT NULL THEN 1 ELSE 0 END) AS outcomes_recorded,
                    SUM(CASE WHEN status = 'Worked' THEN 1 ELSE 0 END) AS worked_cases,
                    SUM(CASE WHEN status = 'Needs Escalation' THEN 1 ELSE 0 END) AS escalated_cases,
                    SUM(CASE WHEN status = 'Awaiting Follow-up' THEN 1 ELSE 0 END) AS awaiting_cases
                FROM cases
                """
            ).fetchone()

        total = int(row["total_cases"] or 0)
        verified = int(row["verified_cases"] or 0)
        outcomes_recorded = int(row["outcomes_recorded"] or 0)
        worked = int(row["worked_cases"] or 0)
        escalated = int(row["escalated_cases"] or 0)
        awaiting = int(row["awaiting_cases"] or 0)
        recovery_rate = (
            round((worked / outcomes_recorded) * 100.0, 1)
            if outcomes_recorded > 0
            else 0.0
        )

        return ImpactMetrics(
            total_cases_diagnosed=total,
            treatments_verified=verified,
            outcomes_recorded=outcomes_recorded,
            worked_cases=worked,
            escalated_cases=escalated,
            awaiting_followup_cases=awaiting,
            recovery_success_rate=recovery_rate,
        )

    def close(self) -> None:
        """Close underlying SQLite connection."""
        with self._lock:
            self._conn.close()
