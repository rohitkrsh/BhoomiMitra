from __future__ import annotations

import re
from typing import Any, Optional

import httpx

from app.config import OPENAI_API_KEY, OPENAI_MODEL
from app.database import Database
from app.services.calculator import STATE_STAMP_DUTY, format_inr

CITY_TO_STATE: dict[str, str] = {
    "pune": "Maharashtra",
    "mumbai": "Maharashtra",
    "karjat": "Maharashtra",
    "raigad": "Maharashtra",
    "hinjewadi": "Maharashtra",
    "nashik": "Maharashtra",
    "bengaluru": "Karnataka",
    "bangalore": "Karnataka",
    "devanahalli": "Karnataka",
    "doddaballapura": "Karnataka",
    "mysuru": "Karnataka",
    "hyderabad": "Telangana",
    "shadnagar": "Telangana",
    "yadadri": "Telangana",
    "chennai": "Tamil Nadu",
    "ecr": "Tamil Nadu",
    "omr": "Tamil Nadu",
    "coimbatore": "Tamil Nadu",
    "ahmedabad": "Gujarat",
    "sanand": "Gujarat",
    "dholera": "Gujarat",
    "surat": "Gujarat",
    "noida": "Uttar Pradesh",
    "greater noida": "Uttar Pradesh",
    "jewar": "Uttar Pradesh",
    "yeida": "Uttar Pradesh",
    "lucknow": "Uttar Pradesh",
}

STATE_RECORD_INFO: dict[str, dict[str, str]] = {
    "Maharashtra": {
        "record": "7/12 Utara (Satbara) & 8A Extract on Mahabhumi",
        "authority": "PMRDA / Collector NA Order & MahaRERA",
        "agri_rule": "Buying agricultural land generally requires existing farmer status (or agricultural-to-NA converted plots).",
    },
    "Karnataka": {
        "record": "Bhoomi RTC (Pahani), Mutation Register (MR) & Akarbandh",
        "authority": "BMRDA / BIAAPA / BDA, DC Conversion & A-Khata / E-Khata",
        "agri_rule": "Post-2020 Land Reforms amendment, non-farmers can also purchase agricultural land in Karnataka (subject to ceilings & non-PTCL check).",
    },
    "Telangana": {
        "record": "Bhu Bharati / Dharani Passbook & Link Documents",
        "authority": "HMDA / DTCP Final Layout Permit, NALA Conversion & TSRERA",
        "agri_rule": "Verify land is outside Sec 22A prohibited list and outside lake FTL / Nala buffer zones.",
    },
    "Tamil Nadu": {
        "record": "Computerized Patta, Chitta, A-Register & FMB Sketch",
        "authority": "DTCP / CMDA Layout Approval, TNRERA & 30-Yr TNREGINET EC",
        "agri_rule": "Check CRZ coastal limits near ECR and historical monsoon flood elevation before purchasing.",
    },
    "Gujarat": {
        "record": "AnyROR 7/12, 8A & Village Form 6 (Hak Patrak)",
        "authority": "AUDA / Town Planning (TP) Form-F & Collector NA Order",
        "agri_rule": "Non-agriculturists should focus on NA-approved plots or finalized TP scheme plots.",
    },
    "Uttar Pradesh": {
        "record": "UP Bhulekh Khatauni & Authority Lease/Allotment Deed",
        "authority": "YEIDA / GNIDA / LDA Authority Sector Allotment & UP-RERA",
        "agri_rule": "Prefer Authority-allotted sector plots or RERA-approved townships over unauthorized colony carvings.",
    },
}


def _extract_budget_inr(message: str, explicit_lakhs: Optional[float] = None) -> Optional[int]:
    if explicit_lakhs is not None and explicit_lakhs > 0:
        return int(explicit_lakhs * 100_000)

    text = message.lower().replace(",", "")
    cr_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:cr|crore|crores)\b", text)
    if cr_match:
        return int(float(cr_match.group(1)) * 10_000_000)

    lakh_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:l|lac|lacs|lakh|lakhs)\b", text)
    if lakh_match:
        return int(float(lakh_match.group(1)) * 100_000)

    return None


def _detect_state(message: str, explicit_state: Optional[str] = None) -> Optional[str]:
    if explicit_state and explicit_state.strip():
        return explicit_state.strip()
    lower = message.lower()
    for state in STATE_RECORD_INFO:
        if state.lower() in lower:
            return state
    for city, state in CITY_TO_STATE.items():
        if re.search(rf"\b{re.escape(city)}\b", lower):
            return state
    return None


def _detect_land_type(message: str) -> Optional[str]:
    lower = message.lower()
    if any(k in lower for k in ["farmhouse", "farm house", "weekend home", "orchard"]):
        return "Farmhouse Land"
    if any(k in lower for k in ["agricultural", "agri", "farmland", "farm land", "farming"]):
        return "Agricultural Land"
    if any(k in lower for k in ["commercial", "warehouse", "shop", "highway", "industrial"]):
        return "Commercial Land"
    if any(k in lower for k in ["na plot", "na approved", "collector na", "non agricultural", "non-agricultural"]):
        return "NA Approved Plot"
    if any(k in lower for k in ["residential", "villa", "home", "house", "plot"]):
        return "Residential Plot"
    return None


def _try_openai_summary(
    user_message: str,
    state: Optional[str],
    plots: list[dict[str, Any]],
    agents: list[dict[str, Any]],
) -> Optional[str]:
    """Optional OpenAI enhancement when OPENAI_API_KEY is configured in environment."""
    if not OPENAI_API_KEY:
        return None

    plot_lines = [
        f"- {p['title']} ({p['city']}, {p['state']}) | {p['area_display']} | {format_inr(p['price_inr'])} | {p['title_status']}"
        for p in plots[:3]
    ]
    agent_lines = [
        f"- {a['name']} ({a['city']}, {a['state']}) | {a['title']} | {a['rera_reg']}"
        for a in agents[:2]
    ]
    system_prompt = (
        "You are BhoomiMitra AI, an expert Indian land-buying advisor. "
        "Give clear, practical, legally cautious advice (4-6 sentences max) tailored to Indian land laws "
        "(7/12 Utara, RTC/Pahani, Patta, 30-year EC, NA conversion, RERA/DTCP/HMDA/BMRDA). "
        "Mention relevant verified plots or human advisors from the provided context when helpful.\n\n"
        f"Detected State: {state or 'Pan-India'}\n"
        f"Matching Verified Plots:\n{chr(10).join(plot_lines) or 'None'}\n"
        f"Matching Human Advisors:\n{chr(10).join(agent_lines) or 'None'}"
    )
    try:
        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {OPENAI_API_KEY}"},
            json={
                "model": OPENAI_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": 0.3,
                "max_tokens": 260,
            },
            timeout=12.0,
        )
        if resp.status_code == 200:
            data = resp.json()
            return str(data["choices"][0]["message"]["content"]).strip()
    except Exception:
        return None
    return None


def generate_advisor_response(
    database: Database,
    message: str,
    explicit_state: Optional[str] = None,
    budget_lakhs: Optional[float] = None,
) -> dict[str, Any]:
    """Generate structured, India-aware land buying guidance + live plot/agent matches."""
    detected_state = _detect_state(message, explicit_state)
    detected_land_type = _detect_land_type(message)
    budget_inr = _extract_budget_inr(message, budget_lakhs)
    lower = message.lower()

    # Fetch matching plots with progressive fallback so user always gets useful recommendations
    matched_plots = database.list_plots(
        state=detected_state,
        land_type=detected_land_type,
        max_price_inr=budget_inr,
    )
    if not matched_plots and (detected_state or budget_inr):
        matched_plots = database.list_plots(state=detected_state, max_price_inr=budget_inr)
    if not matched_plots and detected_state:
        matched_plots = database.list_plots(state=detected_state)
    if not matched_plots and detected_land_type:
        matched_plots = database.list_plots(land_type=detected_land_type)
    if not matched_plots:
        matched_plots = database.list_plots(featured_only=True)
    matched_plots = matched_plots[:3]

    matched_agents = database.list_agents(state=detected_state) if detected_state else database.list_agents()
    matched_agents = matched_agents[:2]

    # Build targeted India land legal checklist & recommendations
    legal_checks: list[str] = []
    action_steps: list[str] = []
    topic_notes: list[str] = []

    if detected_state and detected_state in STATE_RECORD_INFO:
        info = STATE_RECORD_INFO[detected_state]
        legal_checks.append(f"Primary Record: Verify {info['record']}.")
        legal_checks.append(f"Sanction Check: Confirm {info['authority']}.")
        topic_notes.append(f"For **{detected_state}**, {info['agri_rule']}")
    else:
        legal_checks.append("Verify state Record of Rights (7/12 Utara, RTC/Pahani, Patta/Chitta, or Khatauni).")
        legal_checks.append("Confirm Master Plan zoning and local planning authority / RERA layout approval.")

    if any(k in lower for k in ["ec", "encumbrance", "title", "legal", "document", "checklist", "fraud", "scam", "verify"]):
        legal_checks.extend(
            [
                "Obtain a 30-Year Encumbrance Certificate (Form 15/16) to rule out active bank liens or double sales.",
                "Trace the unbroken Mother Deed chain & verify Family Tree (legal heirs) for ancestral parcels.",
                "Commission an independent land advocate search report + public newspaper notice before paying large advances.",
            ]
        )
        topic_notes.append(
            "Never pay more than a small refundable token before an independent advocate verifies the 30-year title chain and physically confirms survey boundaries."
        )

    if any(k in lower for k in ["na ", "na-", "non-agricultural", "conversion", "zoning", "rera", "dtcp", "hmda", "bmrda"]):
        legal_checks.append("Confirm formal NA / DC / NALA conversion order rather than relying on informal Gram Panchayat layouts.")
        topic_notes.append(
            "Residential home loans from PSU/private banks require proper NA conversion plus local town-planning sanction (PMRDA/BMRDA/HMDA/DTCP/AUDA)."
        )

    if any(k in lower for k in ["stamp", "duty", "registration", "cost", "tax", "budget", "charges"]):
        duty_state = detected_state or "Maharashtra"
        duty = STATE_STAMP_DUTY.get(duty_state, STATE_STAMP_DUTY["Maharashtra"])
        topic_notes.append(
            f"In **{duty_state}**, budget roughly **{duty['stamp_pct']}% stamp duty + {duty['reg_pct']}% registration** on top of the land price (plus ₹20k–₹35k for advocate title search & survey). {duty['note']}"
        )

    if any(k in lower for k in ["agri", "farm", "farmer", "farmhouse"]):
        legal_checks.append("Verify non-tribal, non-forest/eco-sensitive status, and legally recorded village-map road access.")
        action_steps.append("Check soil type, borewell yield, and state farmer-eligibility rules before booking.")

    if budget_inr:
        topic_notes.append(
            f"With a target budget of **{format_inr(budget_inr)}**, keep ~8–10% aside for stamp duty, registration, boundary survey, and legal title audit."
        )

    if not legal_checks:
        legal_checks = [
            "Pull 30-Year Encumbrance Certificate (EC) and verify Mother Deed chain.",
            "Confirm NA conversion and local planning / RERA approval.",
            "Verify physical boundary demarcation (Mojani / 11E / FMB) and legal road access.",
        ]

    action_steps.extend(
        [
            "Shortlist 2–3 verified plots below and review their legal docket & verification score.",
            "Book a free 1-on-1 call with the matched local RERA-registered BhoomiMitra land advisor.",
            "Use the Land Unit & Stamp Duty Calculator in Guides & Tools to estimate your all-in closing cost.",
        ]
    )

    llm_summary = _try_openai_summary(message, detected_state, matched_plots, matched_agents)
    if llm_summary:
        summary = llm_summary
        powered_by = f"OpenAI ({OPENAI_MODEL}) + BhoomiMitra Live Inventory"
    else:
        location_phrase = f"in **{detected_state}**" if detected_state else "across India's high-growth corridors"
        type_phrase = detected_land_type or "clear-title land"
        lead = f"Here is your tailored BhoomiMitra advisory for buying **{type_phrase}** {location_phrase}."
        summary = " ".join([lead] + topic_notes) if topic_notes else (
            f"{lead} Focus on verified ownership records, 30-year encumbrance clearance, proper zoning/NA sanctions, and physical survey demarcation before paying an advance."
        )
        powered_by = "BhoomiMitra India Land Intelligence Engine"

    return {
        "query": message,
        "detected_state": detected_state,
        "detected_land_type": detected_land_type,
        "detected_budget_formatted": format_inr(budget_inr) if budget_inr else None,
        "summary": summary,
        "legal_checks": legal_checks[:5],
        "action_steps": action_steps[:4],
        "recommended_plots": matched_plots,
        "recommended_agents": matched_agents,
        "powered_by": powered_by,
    }
