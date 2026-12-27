from __future__ import annotations

import re
from typing import Any, Optional

import httpx

from app.config import OPENAI_API_KEY, OPENAI_MODEL
from app.database import Database
from app.services.calculator import STATE_STAMP_DUTY, format_inr

LOCALITY_TO_CITY: dict[str, str] = {
    "gaya": "Gaya",
    "chandauti": "Gaya",
    "tekari": "Gaya",
    "manpur": "Gaya",
    "buniyadganj": "Gaya",
    "cherki": "Gaya",
    "gaya airport": "Gaya",
    "airport": "Gaya",
    "anmmch": "Gaya",
    "cusb": "Gaya",
    "falgu": "Gaya",
    "magadh": "Gaya",
    "bodh gaya": "Bodh Gaya",
    "bodhgaya": "Bodh Gaya",
    "domuhan": "Bodh Gaya",
    "sujata": "Bodh Gaya",
    "bakrour": "Bodh Gaya",
    "mahabodhi": "Bodh Gaya",
    "iim": "Bodh Gaya",
    "dobhi": "Dobhi",
    "nh-19": "Dobhi",
    "nh19": "Dobhi",
    "gt road": "Dobhi",
    "imc": "Dobhi",
    "sherghati": "Dobhi",
    "amas": "Dobhi",
    "patna": "Patna",
    "bihta": "Patna",
    "danapur": "Patna",
    "iit patna": "Patna",
    "rajgir": "Rajgir",
    "nalanda": "Rajgir",
    "glass bridge": "Rajgir",
}

CORRIDOR_INFO: dict[str, dict[str, str]] = {
    "Gaya": {
        "record": "Bihar Bhumi Jamabandi Register-II, CS/RS Khatiyan & Online Lagan Receipt (biharbhumi.bihar.gov.in)",
        "authority": "Gaya Municipal / Planning Area Sanction, Bihar RERA & Gaya Sub-Registrar 30-Yr EC",
        "tip": "Always confirm seller's active Jamabandi Register-II in their own name, fresh Circle Officer LPC, and physical Amin boundary survey before paying Bayana in Gaya.",
        "stamp_zone": "Gaya Municipal (Urban)",
    },
    "Bodh Gaya": {
        "record": "Bihar Bhumi Jamabandi Register-II, Raiyati Khatiyan & Circle Officer LPC (Bodh Gaya Anchal)",
        "authority": "Bodh Gaya Nagar Parishad, Bihar RERA & ASI Heritage Buffer Distance Check",
        "tip": "Around Domuhan, Magadh University Road, and Sujata, verify the Khesra is Raiyati (non-Gair Mazarua) and outside ASI prohibited zones near Mahabodhi Temple.",
        "stamp_zone": "Bodh Gaya / Nagar Parishad",
    },
    "Dobhi": {
        "record": "Dobhi Anchal Jamabandi Register-II, RS Khatiyan & Sherghati/Gaya Sub-Registrar 30-Yr EC",
        "authority": "NH-19 Right-of-Way & IMC Gaya Compulsory Acquisition Map Clearance",
        "tip": "For commercial or warehousing plots near Dobhi NH-19 and IMC Gaya, confirm the Khesra is outside NHAI widening and industrial acquisition notifications.",
        "stamp_zone": "Gaya Rural (Gram Panchayat)",
    },
    "Patna": {
        "record": "Bihar Bhumi Jamabandi Register-II, Online Mutation & Patna District Sub-Registrar 30-Yr EC",
        "authority": "Bihar RERA (rera.bihar.gov.in) & Greater Patna / Bihta Master Plan Zoning",
        "tip": "Along Bihta–Danapur corridor, prioritize Bihar RERA-registered layouts with clear flood-elevation drainage and bank loan approval.",
        "stamp_zone": "Patna Municipal (Urban)",
    },
    "Rajgir": {
        "record": "Rajgir Anchal Jamabandi Register-II, Khatiyan & Biharsharif/Rajgir Registry 30-Yr EC",
        "authority": "Forest Department Eco-Zone Boundary Check & Amin Revenue Map (Naksha)",
        "tip": "Near Nalanda University and Rajgir hills, verify the plot is pure Raiyati and outside reserved forest / eco-sensitive boundaries.",
        "stamp_zone": "Rajgir / Nalanda",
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


def _detect_city(message: str, explicit_city: Optional[str] = None) -> Optional[str]:
    if explicit_city and explicit_city.strip() and explicit_city.strip().lower() != "bihar":
        return explicit_city.strip()
    lower = message.lower()
    # Check multi-word localities first so "bodh gaya" matches before "gaya"
    for key in sorted(LOCALITY_TO_CITY.keys(), key=len, reverse=True):
        if re.search(rf"\b{re.escape(key)}\b", lower):
            return LOCALITY_TO_CITY[key]
    return None


def _detect_land_type(message: str) -> Optional[str]:
    lower = message.lower()
    if any(k in lower for k in ["farmhouse", "farm house", "orchard", "retreat", "weekend"]):
        return "Farmhouse Land"
    if any(k in lower for k in ["agricultural", "agri", "farmland", "farm land", "farming"]):
        return "Agricultural Land"
    if any(k in lower for k in ["commercial", "warehouse", "shop", "highway", "industrial", "imc", "nh-19"]):
        return "Commercial Land"
    if any(k in lower for k in ["na plot", "na approved", "non agricultural", "non-agricultural"]):
        return "NA Approved Plot"
    if any(k in lower for k in ["residential", "villa", "home", "house", "plot", "katha", "decimal"]):
        return "Residential Plot"
    return None


def _try_openai_summary(
    user_message: str,
    city: Optional[str],
    plots: list[dict[str, Any]],
    advisors: list[dict[str, Any]],
) -> Optional[str]:
    """Optional OpenAI enhancement when OPENAI_API_KEY is configured in environment."""
    if not OPENAI_API_KEY:
        return None

    plot_lines = [
        f"- {p['title']} ({p['city']}, Bihar) | {p['area_display']} | {format_inr(p['price_inr'])} | {p['title_status']}"
        for p in plots[:3]
    ]
    advisor_lines = [
        f"- {a['name']} ({a['city']}, Bihar) | {a['title']} | {a['rera_reg']}"
        for a in advisors[:2]
    ]
    system_prompt = (
        "You are BhoomiMitra AI, an expert Bihar & Gaya land-buying advisor. "
        "Give clear, practical, legally cautious advice (4-6 sentences max) tailored to Bihar land laws "
        "(Bihar Bhumi Jamabandi Register-II, CS/RS Khatiyan, online Lagan, Dakhil-Kharij mutation, LPC, "
        "non-Gair Mazarua / non-Bhoodan check, Bihar RERA, Katha/Decimal units, and Gaya/Bihar MVR stamp duty). "
        "Mention relevant verified plots or local human Land Advisors when helpful.\n\n"
        f"Detected Bihar Corridor: {city or 'Gaya & Bihar'}\n"
        f"Matching Verified Plots:\n{chr(10).join(plot_lines) or 'None'}\n"
        f"Matching Human Land Advisors:\n{chr(10).join(advisor_lines) or 'None'}"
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
    """Generate structured Bihar & Gaya land buying guidance + live plot/advisor matches."""
    detected_city = _detect_city(message, explicit_state)
    detected_land_type = _detect_land_type(message)
    budget_inr = _extract_budget_inr(message, budget_lakhs)
    lower = message.lower()

    matched_plots = database.list_plots(
        city=detected_city,
        land_type=detected_land_type,
        max_price_inr=budget_inr,
    )
    if not matched_plots and (detected_city or budget_inr):
        matched_plots = database.list_plots(city=detected_city, max_price_inr=budget_inr)
    if not matched_plots and detected_city:
        matched_plots = database.list_plots(city=detected_city)
    if not matched_plots and detected_land_type:
        matched_plots = database.list_plots(land_type=detected_land_type)
    if not matched_plots:
        matched_plots = database.list_plots(featured_only=True)
    matched_plots = matched_plots[:3]

    matched_advisors = database.list_agents(city=detected_city) if detected_city else database.list_agents()
    if not matched_advisors:
        matched_advisors = database.list_agents()
    matched_advisors = matched_advisors[:2]

    legal_checks: list[str] = []
    action_steps: list[str] = []
    topic_notes: list[str] = []

    corridor_key = detected_city if detected_city in CORRIDOR_INFO else "Gaya"
    info = CORRIDOR_INFO[corridor_key]
    legal_checks.append(f"Primary Record: Verify {info['record']}.")
    legal_checks.append(f"Approval & Clearance: Confirm {info['authority']}.")
    topic_notes.append(f"For **{detected_city or 'Gaya & Bihar'}**, {info['tip']}")

    if any(k in lower for k in ["jamabandi", "khatiyan", "dakhil", "mutation", "lpc", "ec", "title", "legal", "document", "gair mazarua", "verify", "fraud", "kewala"]):
        legal_checks.extend(
            [
                "Verify seller's active Jamabandi Register-II & 2025–26 online Lagan receipt on biharbhumi.bihar.gov.in.",
                "Confirm Khatiyan clearly shows Raiyati tenure — never buy Gair Mazarua Aam/Khas, Bhoodan, or Rok Suchi land.",
                "Obtain a 30-Year Sub-Registrar EC (Gaya Collectorate / Registry Office) and a fresh Circle Officer LPC before paying Bayana.",
            ]
        )
        topic_notes.append(
            "Under Bihar Registration rules, ensure Jamabandi is live in the seller's own name before booking, and file Online Dakhil-Kharij immediately after Kewala registration."
        )

    if any(k in lower for k in ["rera", "layout", "loan", "bank", "emi", "approved"]):
        legal_checks.append("Check Bihar RERA registration (rera.bihar.gov.in) for plotted projects and confirm bank loan eligibility (SBI/PNB/HDFC).")
        topic_notes.append(
            "Banks in Gaya and Patna finance up to 70–75% LTV on Bihar RERA or Municipal-approved residential plots with clean Jamabandi & LPC."
        )

    if any(k in lower for k in ["stamp", "duty", "registration", "mvr", "cost", "katha", "decimal", "dhur", "budget"]):
        duty = STATE_STAMP_DUTY[info["stamp_zone"]]
        topic_notes.append(
            f"In **{info['stamp_zone']}**, budget ~**{duty['stamp_pct']}% stamp duty + {duty['reg_pct']}% registration** on the Bihar MVR value (plus ~₹15k–₹20k for advocate search & Amin boundary survey). In Gaya/Magadh, **1 Katha = 3.125 Decimal = 1,361.25 sq.ft**."
        )

    if any(k in lower for k in ["agri", "farm", "farmhouse", "orchard"]):
        legal_checks.append("Verify pure Raiyati Khatiyan, non-Bhoodan / non-Ceiling status, and recorded Mauza Naksha road access.")
        action_steps.append("Inspect borewell water table, orchard/soil health, and ASI/forest buffer limits on-site.")

    if budget_inr:
        topic_notes.append(
            f"With a target budget of **{format_inr(budget_inr)}**, keep ~8.5–9% aside for Bihar stamp duty, registry fees, and online Dakhil-Kharij."
        )

    action_steps.extend(
        [
            "Shortlist 2–3 verified Gaya/Bihar plots below and inspect their Jamabandi, price trend & locality rating.",
            "Book a free 1-on-1 call with the matched local Bihar RERA Land Advisor for a ground site visit.",
            "Use our Bihar Katha/Decimal Converter, MVR Stamp Duty & EMI Calculator in Tools & Guides.",
        ]
    )

    llm_summary = _try_openai_summary(message, detected_city, matched_plots, matched_advisors)
    if llm_summary:
        summary = llm_summary
        powered_by = f"OpenAI ({OPENAI_MODEL}) + BhoomiMitra Bihar Inventory"
    else:
        location_phrase = f"in **{detected_city}, Bihar**" if detected_city else "across **Gaya & Bihar's** top growth corridors"
        type_phrase = detected_land_type or "clear-title Raiyati land"
        lead = f"Here is your tailored BhoomiMitra advisory for buying **{type_phrase}** {location_phrase}."
        summary = " ".join([lead] + topic_notes)
        powered_by = "BhoomiMitra Bihar & Gaya Land Intelligence Engine"

    return {
        "query": message,
        "detected_state": detected_city or "Bihar",
        "detected_city": detected_city,
        "detected_land_type": detected_land_type,
        "detected_budget_formatted": format_inr(budget_inr) if budget_inr else None,
        "summary": summary,
        "legal_checks": legal_checks[:5],
        "action_steps": action_steps[:4],
        "recommended_plots": matched_plots,
        "recommended_agents": matched_advisors,
        "powered_by": powered_by,
    }
