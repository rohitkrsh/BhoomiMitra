from __future__ import annotations

import io
import re
from typing import Any

from pypdf import PdfReader

DOC_TYPE_PATTERNS: list[tuple[str, list[str]]] = [
    ("7/12 Utara / Satbara & 8A Extract", ["7/12", "satbara", "utara", "bhogvatadar", "itar hakka", "ferfar", "talathi"]),
    ("Encumbrance Certificate (EC)", ["encumbrance", "form 15", "form 16", "nil encumbrance", "sub-registrar", "tnreginet"]),
    ("Non-Agricultural (NA) / DC Conversion Order", ["non-agricultural", "na order", "collector na", "dc conversion", "nala conversion", "section 44"]),
    ("Patta / Chitta / RTC (Pahani)", ["patta", "chitta", "fmb", "pahani", "rtc", "bhoomi", "akarbandh", "khatauni"]),
    ("RERA / Town Planning Layout Sanction", ["rera", "maharera", "hmda", "dtcp", "bmrda", "biaapa", "pmrda", "auda", "yeida", "layout permit"]),
    ("Sale Deed / Agreement to Sell / Mother Deed", ["sale deed", "mother deed", "vendor", "purchaser", "conveyance", "agreement to sell", "consideration"]),
]

GREEN_SIGNALS: list[tuple[str, list[str], str]] = [
    ("Class-1 / Freehold Ownership", ["freehold", "class-1", "class 1", "bhogvatadar class 1", "clear title", "absolute owner"], "Strong ownership indicator — verify against original mother deed."),
    ("Nil / Clear Encumbrance", ["nil encumbrance", "zero encumbrance", "no encumbrance", "form 16", "free from all encumbrances"], "Indicates no registered liens in the covered period; ensure 30-year continuous span."),
    ("NA / Conversion Order Mentioned", ["collector na", "na order", "dc conversion", "nala", "non-agricultural order", "converted for residential"], "Confirms land-use conversion; cross-check the order number on the state revenue portal."),
    ("RERA / Planning Authority Approval", ["maharera", "tsrera", "tnrera", "uprera", "hmda", "dtcp", "bmrda", "biaapa", "pmrda", "auda", "yeida"], "Town-planning or RERA approval detected; verify registration validity online."),
    ("Survey / Demarcation Reference", ["mojani", "11e sketch", "fmb", "demarcated", "survey map", "akarbandh"], "Physical survey document referenced; verify boundary stones on-site."),
    ("Mutation / Khata Updated", ["a-khata", "e-khata", "mutation completed", "ferfar certified", "patta transferred"], "Indicates revenue records were updated to the seller's name."),
]

RED_FLAG_SIGNALS: list[tuple[str, list[str], str, int]] = [
    ("Class-2 / Inam / Tribal / Restricted Tenure", ["class-2", "class 2", "inam", "tribal", "ptcl", "wakf", "waqf", "section 22a", "prohibited list", "forest land"], "Restricted tenure land often cannot be transferred without prior Collector/Government permission.", 25),
    ("Active Mortgage / Bank Lien / Charge", ["mortgage", "hypothecation", "bank loan pending", "charge created", "lien", "equitable mortgage", "attached by bank"], "Active financial encumbrance detected — demand a registered Release Deed / Bank NOC before paying.", 22),
    ("Litigation / Court Stay / Lis Pendens", ["litigation", "court stay", "injunction", "lis pendens", "dispute", "civil suit", "attachment order"], "Active legal dispute detected — walk away or wait for certified final court dismissal.", 28),
    ("General Power of Attorney (GPA) Transfer", ["general power of attorney", "gpa holder", "irrevocable poa", "power of attorney sale"], "GPA sales do not confer valid title by themselves; verify principal owner is alive and signs the Sale Deed.", 16),
    ("Informal / Unapproved Layout Risk", ["gram panchayat layout", "gunthewari", "unapproved layout", "unauthorized colony", "b-khata", "notary sale"], "Unapproved or B-Khata plots face bank-loan rejection and demolition/regularization risk.", 20),
    ("Environmental / FTL / Buffer Zone", ["ftl", "full tank level", "nala buffer", "lake buffer", "crz-i", "eco-sensitive", "green belt", "road widening"], "Construction may be prohibited inside waterbody, coastal, or green-belt buffers.", 18),
    ("Minor / Undivided Ancestral Share", ["minor share", "undivided share", "coparcener", "ancestral property", "legal heirs pending"], "All adult legal heirs must sign or execute a registered Release Deed; minor sales require court permission.", 14),
]


def extract_text_from_upload(filename: str, content_bytes: bytes) -> tuple[str, int]:
    """Extract plain text from PDF or TXT upload. Returns (text, page_count)."""
    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        reader = PdfReader(io.BytesIO(content_bytes))
        pages_text: list[str] = []
        for page in reader.pages:
            pages_text.append(page.extract_text() or "")
        return "\n\n".join(pages_text).strip(), len(reader.pages)

    # Fallback: UTF-8 / Latin-1 text file
    try:
        text = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = content_bytes.decode("latin-1", errors="ignore")
    return text.strip(), 1


def _detect_doc_type(text_lower: str) -> str:
    best_label = "General Indian Land Document"
    best_hits = 0
    for label, keywords in DOC_TYPE_PATTERNS:
        hits = sum(1 for kw in keywords if kw in text_lower)
        if hits > best_hits:
            best_hits = hits
            best_label = label
    return best_label


def _extract_entities(text: str) -> dict[str, list[str]]:
    survey_nums = list(dict.fromkeys(re.findall(
        r"\b(?:survey|sy|gat|khasra|plot|khata)\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Za-z0-9/\-]+)",
        text,
        flags=re.IGNORECASE,
    )))[:6]

    rera_ids = list(dict.fromkeys(re.findall(
        r"\b(?:PRM/KA/RERA/[A-Za-z0-9/]+|P\d{10,}|TSRERA\s*[A-Za-z0-9]+|TN/\d{2}/Layout/[A-Za-z0-9/]+|PR/GJ/[A-Za-z0-9/]+|UPRERA[A-Za-z0-9]+)\b",
        text,
        flags=re.IGNORECASE,
    )))[:4]

    areas = list(dict.fromkeys(re.findall(
        r"\b\d+(?:,\d+)*(?:\.\d+)?\s*(?:sq\.?\s*ft|sqft|sq\.?\s*yd|sq\.?\s*m|guntha|gunthas|acre|acres|cent|cents|hectare|bigha)\b",
        text,
        flags=re.IGNORECASE,
    )))[:6]

    amounts = list(dict.fromkeys(re.findall(
        r"(?:₹|Rs\.?|INR)\s*\d+(?:,\d+)*(?:\.\d+)?(?:\s*(?:Lakh|Lakhs|Cr|Crore|Crores))?",
        text,
        flags=re.IGNORECASE,
    )))[:6]

    return {
        "survey_numbers": survey_nums,
        "rera_ids": rera_ids,
        "area_mentions": areas,
        "amount_mentions": amounts,
    }


def analyze_land_document(filename: str, text: str, page_count: int = 1) -> dict[str, Any]:
    """Scan an Indian land document's text for legal signals, entities, and red flags."""
    cleaned = text.strip()
    lower = cleaned.lower()
    word_count = len(cleaned.split())
    doc_type = _detect_doc_type(lower)
    entities = _extract_entities(cleaned)

    green_hits: list[dict[str, str]] = []
    for title, keywords, note in GREEN_SIGNALS:
        matched = [kw for kw in keywords if kw in lower]
        if matched:
            green_hits.append({"title": title, "matched": ", ".join(matched[:3]), "note": note})

    red_hits: list[dict[str, Any]] = []
    penalty = 0
    for title, keywords, note, weight in RED_FLAG_SIGNALS:
        matched = [kw for kw in keywords if kw in lower]
        if matched:
            red_hits.append({"title": title, "matched": ", ".join(matched[:3]), "note": note, "severity": "High" if weight >= 20 else "Medium"})
            penalty += weight

    # Compute preliminary safety score (higher = safer)
    if word_count < 8:
        safety_score = 45
        risk_level = "Insufficient Text"
        verdict = "Very little readable text was extracted (this may be a scanned image PDF). Share the original PDF with a BhoomiMitra human advisor for manual/advocate review."
    else:
        base_score = 68 + min(26, len(green_hits) * 7) - min(60, penalty)
        safety_score = max(15, min(96, base_score))
        if red_hits and safety_score < 55:
            risk_level = "High Caution"
            verdict = "Serious legal caution indicators were detected in this document. Do NOT pay a token or sign a Sale Deed before an independent land advocate resolves every flagged item."
        elif red_hits or safety_score < 75:
            risk_level = "Moderate Review Needed"
            verdict = "Some items require cross-verification on official state revenue portals and Sub-Registrar records before proceeding."
        else:
            risk_level = "Favorable Preliminary Signals"
            verdict = "Positive title/approval indicators were detected with no major red-flag phrases. Proceed to physical survey verification and an advocate-certified 30-year title search."

    next_steps = [
        "Cross-verify extracted Survey/Gat/Plot numbers directly on the official state RoR portal (Mahabhumi / Bhoomi / TNREGINET / AnyROR / Bhulekh).",
        "Confirm an unbroken 30-year Encumbrance Certificate (EC) and Mother Deed chain matching the current seller.",
    ]
    if red_hits:
        next_steps.insert(0, "Escalate the flagged red items to a BhoomiMitra RERA advisor & empanelled property advocate immediately.")
    else:
        next_steps.append("Schedule an on-site boundary demarcation check (Mojani / 11E / FMB) before paying final consideration.")

    return {
        "filename": filename,
        "page_count": page_count,
        "word_count": word_count,
        "doc_type": doc_type,
        "safety_score": safety_score,
        "risk_level": risk_level,
        "verdict": verdict,
        "entities": entities,
        "green_signals": green_hits,
        "red_flags": red_hits,
        "next_steps": next_steps,
        "excerpt": cleaned[:420] + ("..." if len(cleaned) > 420 else ""),
    }
