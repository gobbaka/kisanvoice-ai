"""Curated, verified external agricultural educational references."""

from app.models import EducationalReference, LanguageCode


def match_educational_references(
    user_text: str,
    detected_topic: str,
    language: LanguageCode,
) -> list[EducationalReference]:
    """Return up to 2 verified educational references only when clearly relevant."""
    combined = f"{user_text} {detected_topic}".lower()
    refs: list[EducationalReference] = []

    def add(title_en: str, title_te: str, source: str, url: str, kind: str) -> None:
        if any(existing.url == url for existing in refs):
            return
        title = title_te if language == "te-IN" else title_en
        refs.append(
            EducationalReference(
                title=title,
                source=source,
                url=url,
                kind=kind,  # type: ignore[arg-type]
            )
        )

    if any(k in combined for k in ("chilli", "mirchi", "మిర్చి", "మిరప", "leaf curl", "ముడత")):
        add(
            "Pest & Disease Management in Chillies (Leaf Curl, Thrips, Mites)",
            "మిర్చిలో పురుగులు మరియు ఆకు ముడత తెగులు యాజమాన్యం",
            "PJTSAU",
            "https://www.youtube.com/watch?v=owQdTavWm_Q",
            "video",
        )

    if any(k in combined for k in ("paddy", "rice", "వరి", "bph", "hopper", "దోమ", "blast")):
        if any(k in combined for k in ("bph", "hopper", "pest", "దోమ", "పురుగు", "yellow", "పసుపు")):
            add(
                "BPH & Pest Management in Rice (PJTSAU)",
                "వరిలో సుడిదోమ మరియు పురుగుల యాజమాన్యం",
                "PJTSAU",
                "https://www.youtube.com/watch?v=HzQhHwcUoU0",
                "video",
            )
        if any(k in combined for k in ("blast", "disease", "spot", "మచ్చ", "తెగులు")):
            add(
                "Rice Blast Disease Research & Overview",
                "వరి అగ్గితెగులు (Rice Blast) సమాచారం",
                "ICAR",
                "https://www.icar.org.in/en/node/5860",
                "guide",
            )
        if any(k in combined for k in ("nursery", "నారు")):
            add(
                "Paddy Nursery Management Practices",
                "వరి నారుమడి యాజమాన్య పద్ధతులు",
                "PJTSAU",
                "https://www.youtube.com/watch?v=8eXGFq9ymvI",
                "video",
            )

    if any(k in combined for k in ("cotton", "పత్తి", "bollworm", "గులాబీ")):
        add(
            "Pink Bollworm Management Strategies in Cotton",
            "పత్తిలో గులాబీ రంగు పురుగు నియంత్రణ వ్యూహాలు",
            "ICAR",
            "https://icar.org.in/sites/default/files/Circulars/PBW-Management-strategies-2019.pdf",
            "guide",
        )

    if any(k in combined for k in ("drip", "irrigation", "water", "drainage", "నీరు", "డ్రిప్", "తడి")):
        if any(k in combined for k in ("paddy", "rice", "వరి")):
            add(
                "Alternate Wetting & Drying (AWD) Water-Saving Method in Paddy",
                "వరిలో నీటి ఆదా (AWD) సాగు పద్ధతి",
                "PJTSAU",
                "https://www.youtube.com/watch?v=bUFBMCBv1xQ",
                "video",
            )
        else:
            add(
                "Crop & Water Management Guidelines",
                "పంటల సాగు మరియు నీటి యాజమాన్య మార్గదర్శకాలు",
                "ICAR",
                "https://icar.org.in/sites/default/files/inline-files/Crop_Management.pdf",
                "guide",
            )

    if any(k in combined for k in ("soil", "fertilizer", "urea", "dap", "compost", "మట్టి", "నేల", "ఎరువు")):
        add(
            "Soil & Nutrient Management Guide",
            "నేల మరియు పోషకాల యాజమాన్య మార్గదర్శి",
            "ICAR-CRIDA",
            "http://www.icar-crida.res.in/Soil_and_nutrient_management.html",
            "guide",
        )

    if any(k in combined for k in ("pest", "thrips", "mite", "whitefly", "insect", "పురుగు", "తెల్లదోమ")):
        add(
            "Biopesticides & Integrated Pest Management Technologies",
            "జీవ పురుగుమందులు మరియు సమగ్ర సస్యరక్షణ పద్ధతులు",
            "ICAR",
            "https://icar.org.in/sites/default/files/Circulars/ICAR%20Technologies%20Biopesticides_0.pdf",
            "guide",
        )

    return refs[:2]
