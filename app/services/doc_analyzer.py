from __future__ import annotations

import io
import re
from typing import Any

from pypdf import PdfReader

DOC_TYPE_PATTERNS: list[tuple[str, list[str]]] = [
    ("Bihar Jamabandi / Register-II & Lagan Receipt", ["jamabandi", "register-ii", "register 2", "lagan", "bihar bhumi", "biharbhumi", "raiyat", "anchal", "mauza"]),
    ("Khatiyan (CS / RS Survey Record)", ["khatiyan", "khata no", "khesra", "thana no", "tauzi", "cadastral", "revisional survey", "raiyati"]),
    ("Dakhil-Kharij (Mutation) Order & LPC", ["dakhil-kharij", "dakhil kharij", "mutation", "lpc", "land possession certificate", "circle officer", "co order"]),
    ("Bihar Sub-Registrar Encumbrance Certificate (EC)", ["encumbrance", "nil encumbrance", "sub-registrar", "gaya registry", "nibandhan", "search report"]),
    ("Bihar RERA / Town Planning Layout Sanction", ["brera", "bihar rera", "rera", "nagar parishad", "gaya municipal", "layout sanction"]),
    ("Kewala / Sale Deed / Mother Deed", ["kewala", "sale deed", "mother deed", "vendor", "vendee", "purchaser", "conveyance", "bayana", "agreement to sell"]),
]

GREEN_SIGNALS: list[tuple[str, list[str], str]] = [
    ("Raiyati / Freehold Clear Title", ["raiyati", "freehold", "clear title", "absolute owner", "private raiyat"], "Strong Bihar private ownership indicator — cross-verify with CS/RS Khatiyan and original Kewala."),
    ("Active Jamabandi & Updated Lagan", ["jamabandi", "register-ii", "lagan paid", "rent receipt", "dakhil-kharij completed", "mutation completed"], "Live revenue entry detected — verify online on biharbhumi.bihar.gov.in."),
    ("Nil / Clear Encumbrance (30-Yr EC)", ["nil encumbrance", "zero encumbrance", "no encumbrance", "free from all encumbrances"], "Indicates no registered mortgages or double sales in the searched period."),
    ("Bihar RERA / Municipal Sanction", ["brera", "bihar rera", "nagar parishad", "gaya municipal", "layout sanctioned", "approved layout"], "Planning or Bihar RERA approval referenced — confirm validity on rera.bihar.gov.in."),
    ("Circle Officer LPC Verified", ["lpc", "land possession certificate", "undisputed possession"], "Confirms peaceful physical possession certified by the local Circle Officer (CO)."),
    ("Amin Survey / Mauza Naksha Checked", ["amin", "naksha", "demarcated", "boundary wall", "survey map"], "Physical measurement referenced — match corner pillars on-site."),
]

RED_FLAG_SIGNALS: list[tuple[str, list[str], str, int]] = [
    ("Gair Mazarua / Govt / Bhoodan / Ceiling Land", ["gair mazarua", "gair-mazarua", "kaiser-e-hind", "bhoodan", "bakasht", "ceiling surplus", "sarkari", "government land", "rok suchi", "waqf", "wakf"], "Restricted government/Bhoodan tenure in Bihar cannot be validly transferred as private freehold — walk away.", 28),
    ("Active Mortgage / Bank Lien / Charge", ["mortgage", "hypothecation", "bank loan pending", "charge created", "lien", "equitable mortgage", "attached by bank"], "Active financial encumbrance detected — demand a registered Release Deed / Bank NOC before paying Bayana.", 22),
    ("Litigation / Court Stay / Title Suit", ["litigation", "court stay", "injunction", "lis pendens", "dispute", "civil suit", "title suit", "attachment order"], "Active civil or revenue court dispute detected — do not proceed without certified final disposal.", 28),
    ("GPA / Unregistered Sale Risk", ["general power of attorney", "gpa holder", "irrevocable poa", "power of attorney sale", "unregistered agreement", "notary sale"], "GPA or unregistered agreements do not confer ownership in Bihar; insist on a registered Kewala signed by the Jamabandi holder.", 18),
    ("Missing Jamabandi / Pending Parimarjan", ["jamabandi not found", "jamabandi missing", "parimarjan pending", "unmutated", "without jamabandi"], "Bihar registration mandates active Jamabandi in the seller's name — resolve Parimarjan/mutation first.", 22),
    ("Floodplain / ASI Heritage / Highway Acquisition", ["floodplain", "riverbed", "falgu bed", "asi buffer", "heritage prohibited", "nhai acquisition", "land acquisition"], "Construction or transfer may be prohibited inside riverbed, Bodh Gaya ASI buffer, or highway acquisition zones.", 18),
    ("Undivided Ancestral / Pattidar Share", ["minor share", "undivided share", "pattidar", "ancestral property", "legal heirs pending", "joint family dispute"], "All adult co-sharers (Pattidars) must sign the Kewala or execute a registered partition/release deed.", 14),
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

    try:
        text = content_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = content_bytes.decode("latin-1", errors="ignore")
    return text.strip(), 1


def _detect_doc_type(text_lower: str) -> str:
    best_label = "General Bihar Land Document"
    best_hits = 0
    for label, keywords in DOC_TYPE_PATTERNS:
        hits = sum(1 for kw in keywords if kw in text_lower)
        if hits > best_hits:
            best_hits = hits
            best_label = label
    return best_label


def _extract_entities(text: str) -> dict[str, list[str]]:
    survey_nums = list(dict.fromkeys(re.findall(
        r"\b(?:khata|khesra|jamabandi|thana|plot|survey|tauzi)\s*(?:no\.?|number|#)?\s*[:\-]?\s*([A-Za-z0-9/\-]+)",
        text,
        flags=re.IGNORECASE,
    )))[:6]

    rera_ids = list(dict.fromkeys(re.findall(
        r"\b(?:BRERAP[A-Za-z0-9/\-]+|BRERA/[A-Za-z0-9/\-]+|P\d{10,})\b",
        text,
        flags=re.IGNORECASE,
    )))[:4]

    areas = list(dict.fromkeys(re.findall(
        r"\b\d+(?:,\d+)*(?:\.\d+)?\s*(?:katha|kathas|decimal|decimals|dismil|dhur|bigha|sq\.?\s*ft|sqft|sq\.?\s*yd|acre|acres)\b",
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
    """Scan a Bihar/Gaya land document's text for legal signals, entities, and red flags."""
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

    if word_count < 8:
        safety_score = 45
        risk_level = "Insufficient Text"
        verdict = "Very little readable text was extracted (this may be a scanned image PDF). Share the original document with a BhoomiMitra Gaya Land Advisor for manual/advocate review."
    else:
        base_score = 68 + min(26, len(green_hits) * 7) - min(60, penalty)
        safety_score = max(15, min(96, base_score))
        if red_hits and safety_score < 55:
            risk_level = "High Caution"
            verdict = "Serious legal caution indicators were detected in this Bihar land record. Do NOT pay Bayana or execute a Kewala before an independent Gaya land advocate resolves every flagged item."
        elif red_hits or safety_score < 75:
            risk_level = "Moderate Review Needed"
            verdict = "Some items require direct verification on biharbhumi.bihar.gov.in and at the District Sub-Registrar Office before proceeding."
        else:
            risk_level = "Favorable Preliminary Signals"
            verdict = "Positive Bihar Raiyati/Jamabandi indicators were detected with no major red-flag phrases. Proceed to physical Amin boundary verification and a 30-year Sub-Registrar title search."

    next_steps = [
        "Verify extracted Khata, Khesra & Jamabandi numbers live on biharbhumi.bihar.gov.in (Register-II & Online Lagan).",
        "Confirm a 30-year Nil Encumbrance Certificate (EC) at the Gaya / District Sub-Registrar Office and verify fresh LPC.",
    ]
    if red_hits:
        next_steps.insert(0, "Escalate the flagged red items to a BhoomiMitra Bihar RERA Land Advisor & local property advocate immediately.")
    else:
        next_steps.append("Schedule an on-site Amin boundary survey matching the Mauza Naksha before final Kewala registration.")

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
