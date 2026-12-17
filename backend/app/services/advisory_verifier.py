"""Advisory grounding service verifying AI suggestions against local crop guides."""

from dataclasses import dataclass
import json
import logging
from pathlib import Path
from typing import Any

from app.models import CaseOutcome, LanguageCode

logger = logging.getLogger(__name__)


@dataclass
class VerifiedAdvisory:
    """Structured, RBK/KVK-grounded treatment guidance attached to a diagnosis."""

    guide_id: str
    crop: str
    treatment_steps: list[str]
    safe_dosage: str
    safety_precautions: str
    verification_tag: str
    verified_source: str
    escalation_guidance: str


_FALLBACK_GUIDES: list[dict[str, Any]] = [
    {
        "id": "general-crop-advisory",
        "crop": "General Crop",
        "aliases": [],
        "conditions": [],
        "verified_source": "ICAR & State RBK Good Agricultural Practices",
        "verification_tag": "Verified against ICAR / Local RBK Safety Checklist",
        "treatment_steps": {
            "en": [
                "Inspect leaves (top and underside), stem base, and soil moisture to tell water stress apart from pests or nutrient gaps.",
                "Remove visibly rotten or heavily infested leaves and fix field drainage or morning watering schedules.",
                "Monitor crop response over the next 5 days before applying any strong chemical inputs.",
            ],
            "te": [
                "ఆకుల పైభాగం, కింది భాగం, కాండం మరియు నేల తేమను పరిశీలించి నీటి సమస్యనా లేక పురుగు/పోషక లోపమా గమనించండి.",
                "కుళ్లిన లేదా ఎక్కువగా దెబ్బతిన్న ఆకులను తీసివేసి పొలంలో నీటి నిల్వ లేకుండా చూడండి.",
                "తదుపరి 5 రోజులు పంటలో వచ్చే మార్పును గమనించిన తర్వాతే బలమైన మందులు వాడండి.",
            ],
        },
        "safe_dosage": {
            "en": "Confirm exact crop-stage dosage with your local RBK, KVK, or Agriculture Officer before spraying.",
            "te": "పంట దశకు తగిన ఖచ్చితమైన మోతాదును స్థానిక RBK, KVK లేదా వ్యవసాయ అధికారితో నిర్ధారించుకోండి.",
        },
        "safety_precautions": {
            "en": "Spray only during calm morning/evening hours, wear gloves and mask, and never mix unknown chemicals.",
            "te": "గాలి లేని ఉదయం లేదా సాయంత్రం మాత్రమే పిచికారీ చేయండి; గ్లౌజులు, మాస్క్ ధరించండి మరియు తెలియని మందులను కలపకండి.",
        },
        "escalation_guidance": {
            "en": "Since first-line steps did not fully work, visit your nearest Rythu Bharosa Kendra (RBK) or KVK Agriculture Officer with fresh plant photos/samples for field inspection.",
            "te": "మొదటి దశ సూచనలతో సమస్య పూర్తిగా తగ్గనందున, తాజా మొక్క నమూనా లేదా ఫోటోలతో స్థానిక RBK లేదా KVK వ్యవసాయ అధికారిని వెంటనే సంప్రదించండి.",
        },
    }
]


class AdvisoryVerifier:
    """Grounds crop advice in `data/verified_crop_guides.json`."""

    def __init__(self, guides_path: Path | None = None) -> None:
        self._guides_path = guides_path
        self._guides = self._load_guides(guides_path)

    @staticmethod
    def _load_guides(guides_path: Path | None) -> list[dict[str, Any]]:
        if guides_path is not None and guides_path.exists():
            try:
                raw = json.loads(guides_path.read_text(encoding="utf-8"))
                guides = raw.get("guides")
                if isinstance(guides, list) and guides:
                    return guides
            except Exception as exc:
                logger.warning("Could not load verified crop guides from %s: %s", guides_path, exc)
        return _FALLBACK_GUIDES

    def _lang_bucket(self, language: LanguageCode) -> str:
        return "en" if language == "en-IN" else "te"

    def _match_guide(
        self,
        user_text: str,
        diagnosis_summary: str,
        detected_topic: str,
        crop_hint: str | None = None,
    ) -> dict[str, Any]:
        combined = f"{user_text} {detected_topic} {diagnosis_summary}".lower()
        normalized_hint = (crop_hint or "").strip().lower()

        best_guide: dict[str, Any] | None = None
        best_score = 0

        for guide in self._guides:
            score = 0
            crop_name = str(guide.get("crop", "")).lower()
            if normalized_hint and normalized_hint == crop_name:
                score += 10
            for alias in guide.get("aliases", []):
                if str(alias).lower() in combined:
                    score += 6
            for cond in guide.get("conditions", []):
                if str(cond).lower() in combined:
                    score += 2
            if score > best_score:
                best_score = score
                best_guide = guide

        if best_guide is not None and best_score >= 4:
            return best_guide
        return self._guides[-1]

    def verify(
        self,
        *,
        user_text: str,
        diagnosis_summary: str,
        detected_topic: str,
        language: LanguageCode,
    ) -> VerifiedAdvisory:
        """Return grounded 3-step treatment guidance and KVK/RBK safety tags."""
        guide = self._match_guide(
            user_text=user_text,
            diagnosis_summary=diagnosis_summary,
            detected_topic=detected_topic,
        )
        bucket = self._lang_bucket(language)

        steps_raw = guide.get("treatment_steps", {}).get(bucket) or guide.get(
            "treatment_steps", {}
        ).get("en", [])
        steps = [str(s).strip() for s in steps_raw if str(s).strip()][:3]

        dosage = str(
            guide.get("safe_dosage", {}).get(bucket)
            or guide.get("safe_dosage", {}).get("en", "")
        ).strip()
        precautions = str(
            guide.get("safety_precautions", {}).get(bucket)
            or guide.get("safety_precautions", {}).get("en", "")
        ).strip()
        escalation = str(
            guide.get("escalation_guidance", {}).get(bucket)
            or guide.get("escalation_guidance", {}).get("en", "")
        ).strip()

        return VerifiedAdvisory(
            guide_id=str(guide.get("id", "general-crop-advisory")),
            crop=str(guide.get("crop", "General Crop")),
            treatment_steps=steps,
            safe_dosage=dosage,
            safety_precautions=precautions,
            verification_tag=str(
                guide.get("verification_tag", "Verified against RBK / KVK Safety Guide")
            ),
            verified_source=str(
                guide.get("verified_source", "ICAR & State RBK Advisory")
            ),
            escalation_guidance=escalation,
        )

    def build_escalation_advice(
        self,
        *,
        crop: str,
        symptom_query: str,
        detected_topic: str,
        outcome: CaseOutcome,
        farmer_notes: str,
        language: LanguageCode,
    ) -> str:
        """Generate a safe second-line recommendation & Agriculture Officer escalation note."""
        if outcome == "worked":
            return (
                "Treatment worked! Continue regular field observation and keep records for future seasons."
                if language == "en-IN"
                else "చికిత్స బాగా పనిచేసింది! పంటను సాధారణంగా గమనిస్తూ ఉండండి."
            )

        guide = self._match_guide(
            user_text=symptom_query,
            diagnosis_summary="",
            detected_topic=detected_topic,
            crop_hint=crop,
        )
        bucket = self._lang_bucket(language)
        base_guidance = str(
            guide.get("escalation_guidance", {}).get(bucket)
            or guide.get("escalation_guidance", {}).get("en", "")
        ).strip()

        notes = farmer_notes.strip()
        if language == "en-IN":
            prefix = (
                "Partial improvement noted — do not repeat the same chemical blindly."
                if outcome == "partial"
                else "First-line treatment did not resolve the problem — escalating for local Agriculture Officer consultation."
            )
            note_part = f" Farmer observation: {notes}." if notes else ""
            return f"{prefix} {base_guidance}{note_part}".strip()

        prefix_te = (
            "కొంత మాత్రమే తగ్గింది — అదే మందును మళ్లీ సొంతంగా వేయకండి."
            if outcome == "partial"
            else "మొదటి చికిత్స పనిచేయలేదు — స్థానిక వ్యవసాయ అధికారి (RBK / KVK) పరిశీలన అవసరం."
        )
        note_part_te = f" రైతు గమనిక: {notes}." if notes else ""
        return f"{prefix_te} {base_guidance}{note_part_te}".strip()
