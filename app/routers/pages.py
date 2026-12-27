from __future__ import annotations

import json
import re
from typing import Any, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from markupsafe import Markup, escape

from app.database import Database
from app.services.advisor import generate_advisor_response
from app.services.auth import get_current_user
from app.services.calculator import (
    STATE_STAMP_DUTY,
    UNIT_TO_SQFT,
    calculate_plot_emi,
    convert_land_area,
    format_inr,
)
from app.services.doc_analyzer import analyze_land_document, extract_text_from_upload

router = APIRouter(tags=["BhoomiMitra Pages"])

BIHAR_CORRIDORS = ["Gaya", "Bodh Gaya", "Dobhi", "Patna", "Rajgir"]
FACING_OPTIONS = ["East", "North", "North-East", "West", "South"]
POSSESSION_OPTIONS = ["Ready for Construction", "Ready to Register", "Immediate Possession"]
SELLER_TYPE_OPTIONS = ["RERA Developer", "Direct Owner"]
SORT_OPTIONS = [
    ("recommended", "Recommended"),
    ("price_asc", "Price: Low to High"),
    ("price_desc", "Price: High to Low"),
    ("rate_asc", "Rate/sq.ft: Low to High"),
    ("score_desc", "Highest Trust Score"),
    ("area_desc", "Largest Plot Area"),
]


def _ordered_corridors(database: Database) -> list[str]:
    existing = database.list_distinct_cities()
    priority = [c for c in BIHAR_CORRIDORS if c in existing]
    rest = [c for c in existing if c not in priority]
    return priority + rest


def _stamp_zone_for_city(city: str) -> str:
    c = city.strip().lower()
    if "bodh" in c:
        return "Bodh Gaya / Nagar Parishad"
    if "dobhi" in c:
        return "Gaya Rural (Gram Panchayat)"
    if "patna" in c:
        return "Patna Municipal (Urban)"
    if "rajgir" in c or "nalanda" in c:
        return "Rajgir / Nalanda"
    return "Gaya Municipal (Urban)"


def _get_db(request: Request) -> Database:
    return request.app.state.db


def _render(request: Request, name: str, context: dict[str, Any], status_code: int = 200) -> HTMLResponse:
    current_user = get_current_user(request)
    saved_ids: set[int] = set()
    if current_user:
        saved_ids = _get_db(request).list_saved_plot_ids(int(current_user["id"]))
    full_ctx = {
        "current_user": current_user,
        "saved_plot_ids": saved_ids,
        **context,
    }
    return request.app.state.templates.TemplateResponse(
        request=request,
        name=name,
        context=full_ctx,
        status_code=status_code,
    )


def _plots_to_map_json(plots: list[dict[str, Any]]) -> str:
    markers = [
        {
            "id": p["id"],
            "title": p["title"],
            "city": p["city"],
            "state": p["state"],
            "locality": p["locality"],
            "land_type": p["land_type"],
            "area_display": p["area_display"],
            "price_formatted": format_inr(p["price_inr"]),
            "verified_score": p["verified_score"],
            "lat": p.get("latitude", 24.7914),
            "lng": p.get("longitude", 85.0002),
        }
        for p in plots
    ]
    return json.dumps(markers)


def format_markdown_bold(text: str) -> Markup:
    """Safely render **bold** markdown segments after HTML escaping."""
    escaped = str(escape(text))
    rendered = re.sub(r"\*\*(.+?)\*\*", r"<strong class='font-semibold text-slate-900'>\1</strong>", escaped)
    return Markup(rendered)


@router.get("/", response_class=HTMLResponse)
def home_page(request: Request) -> HTMLResponse:
    database = _get_db(request)
    return _render(
        request,
        "index.html",
        {
            "active_nav": "home",
            "stats": database.get_dashboard_stats(),
            "featured_plots": database.list_plots(featured_only=True)[:4],
            "top_agents": database.list_agents()[:3],
            "cities": _ordered_corridors(database),
            "land_types": database.list_distinct_land_types(),
        },
    )


@router.get("/plots", response_class=HTMLResponse)
def plots_page(
    request: Request,
    city: Optional[str] = None,
    state: Optional[str] = None,
    land_type: Optional[str] = None,
    max_budget_lakhs: Optional[str] = None,
    min_area_sqft: Optional[str] = None,
    facing: Optional[str] = None,
    corner_only: Optional[str] = None,
    gated_only: Optional[str] = None,
    boundary_only: Optional[str] = None,
    bank_approved_only: Optional[str] = None,
    possession_status: Optional[str] = None,
    seller_type: Optional[str] = None,
    sort_by: str = "recommended",
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    plots = _query_filtered_plots(
        database=database,
        city=city,
        state=state,
        land_type=land_type,
        max_budget_lakhs=max_budget_lakhs,
        min_area_sqft=min_area_sqft,
        facing=facing,
        corner_only=corner_only,
        gated_only=gated_only,
        boundary_only=boundary_only,
        bank_approved_only=bank_approved_only,
        possession_status=possession_status,
        seller_type=seller_type,
        sort_by=sort_by,
        q=q,
    )
    return _render(
        request,
        "plots.html",
        {
            "active_nav": "plots",
            "plots": plots,
            "plots_map_json": _plots_to_map_json(plots),
            "cities": _ordered_corridors(database),
            "land_types": database.list_distinct_land_types(),
            "facing_options": FACING_OPTIONS,
            "possession_options": POSSESSION_OPTIONS,
            "seller_type_options": SELLER_TYPE_OPTIONS,
            "sort_options": SORT_OPTIONS,
            "selected_city": city or "",
            "selected_land_type": land_type or "",
            "selected_budget": max_budget_lakhs or "",
            "selected_min_area": min_area_sqft or "",
            "selected_facing": facing or "",
            "selected_corner": _parse_flag(corner_only),
            "selected_gated": _parse_flag(gated_only),
            "selected_boundary": _parse_flag(boundary_only),
            "selected_bank_approved": _parse_flag(bank_approved_only),
            "selected_possession": possession_status or "",
            "selected_seller_type": seller_type or "",
            "selected_sort": sort_by or "recommended",
            "search_query": q or "",
            "show_compare": True,
        },
    )


@router.get("/partials/plots", response_class=HTMLResponse)
def partial_plots(
    request: Request,
    city: Optional[str] = None,
    state: Optional[str] = None,
    land_type: Optional[str] = None,
    max_budget_lakhs: Optional[str] = None,
    min_area_sqft: Optional[str] = None,
    facing: Optional[str] = None,
    corner_only: Optional[str] = None,
    gated_only: Optional[str] = None,
    boundary_only: Optional[str] = None,
    bank_approved_only: Optional[str] = None,
    possession_status: Optional[str] = None,
    seller_type: Optional[str] = None,
    sort_by: str = "recommended",
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    plots = _query_filtered_plots(
        database=database,
        city=city,
        state=state,
        land_type=land_type,
        max_budget_lakhs=max_budget_lakhs,
        min_area_sqft=min_area_sqft,
        facing=facing,
        corner_only=corner_only,
        gated_only=gated_only,
        boundary_only=boundary_only,
        bank_approved_only=bank_approved_only,
        possession_status=possession_status,
        seller_type=seller_type,
        sort_by=sort_by,
        q=q,
    )
    return _render(
        request,
        "partials/plot_cards.html",
        {
            "plots": plots,
            "plots_map_json": _plots_to_map_json(plots),
            "sync_map": True,
            "show_compare": True,
        },
    )


@router.get("/compare", response_class=HTMLResponse)
def compare_plots_page(request: Request, ids: Optional[str] = None) -> HTMLResponse:
    database = _get_db(request)
    parsed_ids: list[int] = []
    if ids:
        for raw in ids.split(","):
            raw = raw.strip()
            if raw.isdigit():
                pid = int(raw)
                if pid not in parsed_ids:
                    parsed_ids.append(pid)
    compared = database.get_plots_by_ids(parsed_ids) if parsed_ids else database.list_plots(featured_only=True)[:3]
    all_plots = database.list_plots()
    return _render(
        request,
        "compare.html",
        {
            "active_nav": "compare",
            "compared_plots": compared,
            "compared_ids": [int(p["id"]) for p in compared],
            "all_plots": all_plots,
        },
    )


@router.get("/plots/{plot_id}", response_class=HTMLResponse)
def plot_detail_page(request: Request, plot_id: int) -> HTMLResponse:
    database = _get_db(request)
    plot = database.get_plot(plot_id)
    if not plot:
        raise HTTPException(status_code=404, detail="Land plot not found")
    agent = database.get_agent(int(plot["agent_id"]))
    duty_estimate = convert_land_area(
        value=float(plot["area_sqft"]),
        from_unit="sqft",
        price_per_sqft=float(plot["price_per_sqft"]),
        state=_stamp_zone_for_city(str(plot["city"])),
    )
    emi_estimate = calculate_plot_emi(float(plot["price_inr"]))
    return _render(
        request,
        "plot_detail.html",
        {
            "active_nav": "plots",
            "plot": plot,
            "agent": agent,
            "duty_estimate": duty_estimate,
            "emi_estimate": emi_estimate,
        },
    )


@router.get("/plots/{plot_id}/report", response_class=HTMLResponse)
def plot_printable_report(request: Request, plot_id: int) -> HTMLResponse:
    """Clean printable / Save-as-PDF Legal Due-Diligence Report for any verified plot."""
    database = _get_db(request)
    plot = database.get_plot(plot_id)
    if not plot:
        raise HTTPException(status_code=404, detail="Land plot not found")
    agent = database.get_agent(int(plot["agent_id"]))
    duty_estimate = convert_land_area(
        value=float(plot["area_sqft"]),
        from_unit="sqft",
        price_per_sqft=float(plot["price_per_sqft"]),
        state=_stamp_zone_for_city(str(plot["city"])),
    )
    return _render(
        request,
        "plot_report.html",
        {
            "plot": plot,
            "agent": agent,
            "duty_estimate": duty_estimate,
        },
    )


@router.get("/advisors", response_class=HTMLResponse)
@router.get("/agents", response_class=HTMLResponse)
def agents_page(
    request: Request,
    city: Optional[str] = None,
    state: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    agents = database.list_agents(state=state or None, city=city or None, q=q or None)
    return _render(
        request,
        "agents.html",
        {
            "active_nav": "advisors",
            "agents": agents,
            "all_agents": database.list_agents(),
            "cities": _ordered_corridors(database),
            "selected_city": city or "",
            "search_query": q or "",
        },
    )


@router.get("/partials/advisors", response_class=HTMLResponse)
@router.get("/partials/agents", response_class=HTMLResponse)
def partial_agents(
    request: Request,
    city: Optional[str] = None,
    state: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    agents = database.list_agents(state=state or None, city=city or None, q=q or None)
    return _render(request, "partials/agent_cards.html", {"agents": agents, "active_nav": "advisors"})


@router.get("/advisor", response_class=HTMLResponse)
def advisor_page(request: Request, prompt: Optional[str] = None) -> HTMLResponse:
    database = _get_db(request)
    initial_reply = None
    if prompt and prompt.strip():
        initial_reply = generate_advisor_response(database=database, message=prompt.strip())
    return _render(
        request,
        "advisor.html",
        {
            "active_nav": "advisor",
            "cities": _ordered_corridors(database),
            "initial_reply": initial_reply,
            "suggested_prompts": [
                "I want to buy a residential plot in Gaya or Bodh Gaya under ₹50 Lakh. What legal checks do I need?",
                "How do I verify Bihar Bhumi Jamabandi Register-II, Khatiyan, and avoid Gair Mazarua land?",
                "Compare buying a plot near Gaya Airport / Cherki Road vs Domuhan Bodh Gaya Road.",
                "What are the Bihar stamp duty & MVR costs for a 2 Katha plot in Gaya Municipal area?",
                "Find commercial highway plots near Dobhi NH-19 or residential plots in Manpur under ₹45 Lakh.",
            ],
        },
    )


@router.post("/partials/advisor/chat", response_class=HTMLResponse)
def partial_advisor_chat(
    request: Request,
    message: str = Form(...),
    state: str = Form(default=""),
    budget_lakhs: str = Form(default=""),
) -> HTMLResponse:
    database = _get_db(request)
    parsed_budget = None
    if budget_lakhs and budget_lakhs.strip():
        try:
            parsed_budget = float(budget_lakhs.strip())
        except ValueError:
            parsed_budget = None
    reply = generate_advisor_response(
        database=database,
        message=message.strip(),
        explicit_state=state.strip() or None,
        budget_lakhs=parsed_budget,
    )
    return _render(request, "partials/advisor_message.html", {"reply": reply})


@router.get("/documents", response_class=HTMLResponse)
def documents_page(request: Request) -> HTMLResponse:
    database = _get_db(request)
    user = get_current_user(request)
    recent_scans = database.list_document_analyses(
        user_id=int(user["id"]) if user else None,
        limit=6,
    )
    sample_clean = (
        "BIHAR BHUMI JAMABANDI REGISTER-II & KHATIYAN EXTRACT (GAYA DISTRICT)\n"
        "District: Gaya | Anchal: Bodh Gaya | Mauza: Domuhan | Thana No: 358\n"
        "Khata No: 114 | Khesra No: 842 | Jamabandi No: 412/2021 | Area: 2.5 Katha (7.81 Decimal / 3,403 sq.ft)\n"
        "Tenure Type: Raiyati (Freehold Clear Title) — Lagan paid up to 2025-26, Dakhil-Kharij completed.\n"
        "Approvals: Bihar RERA BRERAP00412-1/2024 & Nagar Parishad Bodh Gaya layout sanctioned.\n"
        "Possession & EC: Circle Officer LPC issued; 30-Year Gaya Registry Nil Encumbrance Certificate & Amin Naksha demarcated.\n"
        "Consideration Value: ₹48,00,000"
    )
    sample_risky = (
        "UNREGISTERED AGREEMENT TO SELL (BAYANA) — GAYA OUTER CARVING\n"
        "Khata No: 42 | Khesra No: 190 | Area: 1.5 Katha | Value: Rs. 14,50,000\n"
        "Executed by General Power of Attorney (GPA holder) on undivided share of ancestral property with Pattidar legal heirs pending.\n"
        "Remarks: Jamabandi missing / Parimarjan pending in seller's name; Khatiyan notes Gair Mazarua Khas & active Bank Loan pending (equitable mortgage) plus civil title suit litigation near Falgu bed floodplain."
    )
    return _render(
        request,
        "documents.html",
        {
            "active_nav": "documents",
            "recent_scans": recent_scans,
            "sample_clean": sample_clean,
            "sample_risky": sample_risky,
        },
    )


@router.post("/partials/documents/analyze", response_class=HTMLResponse)
async def partial_analyze_document(
    request: Request,
    document_file: Optional[UploadFile] = File(default=None),
    pasted_text: str = Form(default=""),
    document_label: str = Form(default=""),
) -> HTMLResponse:
    database = _get_db(request)
    user = get_current_user(request)

    filename = document_label.strip() or "pasted-land-document.txt"
    extracted_text = ""
    page_count = 1
    error_msg = ""

    if document_file is not None and document_file.filename:
        filename = document_file.filename
        if not filename.lower().endswith((".pdf", ".txt")):
            error_msg = "Please upload a .pdf or .txt Bihar land document (Jamabandi Register-II, Khatiyan, LPC, Registry EC, or Kewala)."
        else:
            raw_bytes = await document_file.read()
            if len(raw_bytes) > 10 * 1024 * 1024:
                error_msg = "File exceeds the 10 MB limit."
            else:
                try:
                    extracted_text, page_count = extract_text_from_upload(filename, raw_bytes)
                except Exception:
                    error_msg = "Could not parse this PDF file. Please try another PDF or paste the text directly."
    elif pasted_text.strip():
        extracted_text = pasted_text.strip()
    else:
        error_msg = "Upload a PDF/TXT land document or paste extracted document text to run the legal scan."

    if error_msg:
        return _render(request, "partials/doc_analysis_result.html", {"error": error_msg, "report": None})

    report = analyze_land_document(filename=filename, text=extracted_text, page_count=page_count)
    saved = database.save_document_analysis(report, user_id=int(user["id"]) if user else None)
    return _render(
        request,
        "partials/doc_analysis_result.html",
        {"error": "", "report": report, "analysis_id": saved["id"]},
    )


@router.get("/guides", response_class=HTMLResponse)
def guides_page(request: Request) -> HTMLResponse:
    database = _get_db(request)
    default_conversion = convert_land_area(
        value=1.5,
        from_unit="katha",
        price_per_sqft=1350.0,
        state="Gaya Municipal (Urban)",
    )
    default_emi = calculate_plot_emi(3_500_000.0)
    checklist_items = [
        {"id": "jamabandi", "title": "Verify Online Jamabandi Register-II & Lagan Receipt (Bihar Bhumi)", "detail": "Confirm active Jamabandi in seller's name with matching Mauza, Thana, Khata & Khesra numbers."},
        {"id": "khatiyan", "title": "Check CS/RS Khatiyan & Rule Out Gair Mazarua / Bhoodan Land", "detail": "Ensure pure Raiyati private tenure and check Bihar Rok Suchi (prohibited Khesra list)."},
        {"id": "ec30", "title": "Pull 30-Year Gaya / District Sub-Registrar EC (Search Report)", "detail": "Verify nil active bank mortgage, lien, or double Kewala registration for the past 30 years."},
        {"id": "lpc", "title": "Obtain Fresh Circle Officer LPC & Unbroken Kewala Chain", "detail": "Verify Land Possession Certificate (LPC) and all prior Sale Deeds & Pattidar family consents."},
        {"id": "rera_zoning", "title": "Check Bihar RERA & Buffer Clearances (ASI / NHAI / Forest)", "detail": "Verify rera.bihar.gov.in for plotted townships and confirm outside Bodh Gaya ASI or NH-19 acquisition buffers."},
        {"id": "amin_road", "title": "Physical Amin Boundary Survey (Mauza Naksha) & Road Access", "detail": "Match physical plot dimensions in Decimal/Sq.Ft to revenue map and verify legal public road access."},
        {"id": "dakhil_kharij", "title": "Execute Registered Kewala & File Online Dakhil-Kharij (Mutation)", "detail": "Pay stamp duty on Bihar MVR, complete registry, and apply immediately for mutation in your name."},
    ]
    return _render(
        request,
        "guides.html",
        {
            "active_nav": "guides",
            "guides": database.list_guides(),
            "units": UNIT_TO_SQFT,
            "stamp_states": list(STATE_STAMP_DUTY.keys()),
            "conversion": default_conversion,
            "emi": default_emi,
            "checklist_items": checklist_items,
        },
    )


@router.post("/partials/tools/emi", response_class=HTMLResponse)
def partial_calculate_emi(
    request: Request,
    property_price_inr: float = Form(...),
    down_payment_pct: float = Form(25.0),
    interest_rate_pct: float = Form(9.15),
    tenure_years: int = Form(15),
) -> HTMLResponse:
    emi = calculate_plot_emi(
        property_price_inr=property_price_inr,
        down_payment_pct=down_payment_pct,
        interest_rate_pct=interest_rate_pct,
        tenure_years=tenure_years,
    )
    return _render(request, "partials/emi_result.html", {"emi": emi})


@router.get("/post-land", response_class=HTMLResponse)
def post_land_page(request: Request, submitted: Optional[str] = None) -> HTMLResponse:
    return _render(
        request,
        "post_land.html",
        {
            "active_nav": "post_land",
            "cities": BIHAR_CORRIDORS,
            "land_types": [
                "Residential Plot",
                "NA Approved Plot",
                "Commercial Land",
                "Farmhouse Land",
                "Agricultural Land",
            ],
            "facing_options": FACING_OPTIONS,
            "submitted_id": submitted,
        },
    )


@router.post("/post-land")
def post_land_submit(
    request: Request,
    owner_name: str = Form(...),
    owner_phone: str = Form(...),
    owner_email: str = Form(default=""),
    seller_role: str = Form(default="Landowner"),
    title: str = Form(...),
    state: str = Form(default="Bihar"),
    city: str = Form(...),
    locality: str = Form(...),
    land_type: str = Form(...),
    area_sqft: float = Form(...),
    area_display: str = Form(...),
    expected_price_inr: int = Form(...),
    facing: str = Form(default="East"),
    is_corner: Optional[str] = Form(default=None),
    is_gated: Optional[str] = Form(default=None),
    rera_or_survey_no: str = Form(default=""),
    notes: str = Form(default=""),
) -> RedirectResponse:
    created = _get_db(request).create_land_submission(
        {
            "owner_name": owner_name,
            "owner_phone": owner_phone,
            "owner_email": owner_email,
            "seller_role": seller_role,
            "title": title,
            "state": "Bihar",
            "city": city,
            "locality": locality,
            "land_type": land_type,
            "area_sqft": area_sqft,
            "area_display": area_display,
            "expected_price_inr": expected_price_inr,
            "facing": facing,
            "is_corner": _parse_flag(is_corner),
            "is_gated": _parse_flag(is_gated),
            "rera_or_survey_no": rera_or_survey_no,
            "notes": notes,
        }
    )
    return RedirectResponse(url=f"/post-land?submitted={created['id']}", status_code=303)


@router.post("/partials/tools/convert", response_class=HTMLResponse)
def partial_convert_units(
    request: Request,
    value: float = Form(...),
    from_unit: str = Form("katha"),
    price_per_sqft: str = Form(default=""),
    state: str = Form("Gaya Municipal (Urban)"),
) -> HTMLResponse:
    parsed_price = None
    if price_per_sqft and price_per_sqft.strip():
        try:
            parsed_price = float(price_per_sqft.strip())
        except ValueError:
            parsed_price = None
    conversion = convert_land_area(
        value=max(0.01, value),
        from_unit=from_unit,
        price_per_sqft=parsed_price,
        state=state,
    )
    return _render(request, "partials/converter_result.html", {"conversion": conversion})


@router.post("/partials/consultations", response_class=HTMLResponse)
def partial_create_consultation(
    request: Request,
    buyer_name: str = Form(...),
    buyer_phone: str = Form(...),
    buyer_email: str = Form(default=""),
    preferred_city: str = Form(default=""),
    budget_range: str = Form(default="₹25L - ₹75L"),
    land_type: str = Form(default="Residential Plot"),
    message: str = Form(default=""),
    agent_id: str = Form(default=""),
    plot_id: str = Form(default=""),
) -> HTMLResponse:
    database = _get_db(request)
    user = get_current_user(request)
    parsed_agent_id = int(agent_id) if agent_id.strip().isdigit() else None
    parsed_plot_id = int(plot_id) if plot_id.strip().isdigit() else None
    created = database.create_consultation(
        {
            "buyer_name": buyer_name.strip(),
            "buyer_phone": buyer_phone.strip(),
            "buyer_email": buyer_email.strip() or (str(user["email"]) if user else ""),
            "preferred_city": preferred_city.strip(),
            "budget_range": budget_range.strip(),
            "land_type": land_type.strip(),
            "message": message.strip(),
            "agent_id": parsed_agent_id,
            "plot_id": parsed_plot_id,
            "user_id": int(user["id"]) if user else None,
        }
    )
    return _render(request, "partials/booking_success.html", {"consultation": created})


@router.get("/portal", response_class=HTMLResponse)
def agent_portal_page(request: Request, created: Optional[str] = None, scope: str = "all"):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login?next=/portal", status_code=303)
    if current_user["role"] != "agent":
        return _render(
            request,
            "portal_restricted.html",
            {"active_nav": "portal"},
            status_code=403,
        )

    database = _get_db(request)
    filter_agent_id = int(current_user["agent_id"]) if (scope == "mine" and current_user.get("agent_id")) else None
    return _render(
        request,
        "portal.html",
        {
            "active_nav": "portal",
            "scope": scope,
            "stats": database.get_dashboard_stats(),
            "consultations": database.list_consultations(agent_id=filter_agent_id),
            "submissions": database.list_land_submissions(),
            "agents": database.list_agents(),
            "cities": BIHAR_CORRIDORS,
            "land_types": [
                "Residential Plot",
                "NA Approved Plot",
                "Commercial Land",
                "Farmhouse Land",
                "Agricultural Land",
            ],
            "created_banner": created == "plot",
        },
    )


@router.post("/partials/consultations/{consultation_id}/status", response_class=HTMLResponse)
def partial_update_consultation_status(
    request: Request,
    consultation_id: int,
    status: str = Form(...),
) -> HTMLResponse:
    current_user = get_current_user(request)
    if not current_user or current_user["role"] != "agent":
        raise HTTPException(status_code=403, detail="Land Advisor login required to update lead status")
    database = _get_db(request)
    if status not in {"New", "Scheduled", "In Progress", "Completed"}:
        raise HTTPException(status_code=400, detail="Invalid status")
    updated = database.update_consultation_status(consultation_id, status)
    if not updated:
        raise HTTPException(status_code=404, detail="Consultation not found")
    return _render(request, "partials/consultation_row.html", {"c": updated})


@router.post("/portal/plots")
def portal_create_plot(
    request: Request,
    title: str = Form(...),
    state: str = Form(default="Bihar"),
    city: str = Form(...),
    locality: str = Form(...),
    land_type: str = Form(...),
    area_sqft: float = Form(...),
    area_display: str = Form(...),
    price_inr: int = Form(...),
    rera_id: str = Form(default="Bihar RERA / Verification In Progress"),
    title_status: str = Form(default="Clear Raiyati Title • Online Jamabandi Checked"),
    zoning: str = Form(default="Residential (Gaya Planning Area)"),
    road_width_ft: int = Form(default=25),
    water_source: str = Form(default="Borewell & Municipal Line"),
    electricity: str = Form(default="SBPDCL 3-Phase Available"),
    highlights: str = Form(default="Clear road access, Amin surveyed boundary"),
    description: str = Form(...),
    agent_id: int = Form(...),
    latitude: str = Form(default=""),
    longitude: str = Form(default=""),
) -> RedirectResponse:
    current_user = get_current_user(request)
    if not current_user or current_user["role"] != "agent":
        return RedirectResponse(url="/login?next=/portal", status_code=303)

    parsed_lat = _parse_float(latitude)
    parsed_lng = _parse_float(longitude)
    _get_db(request).create_plot(
        {
            "title": title.strip(),
            "state": "Bihar",
            "city": city.strip(),
            "locality": locality.strip(),
            "land_type": land_type.strip(),
            "area_sqft": area_sqft,
            "area_display": area_display.strip(),
            "price_inr": price_inr,
            "rera_id": rera_id.strip(),
            "title_status": title_status.strip(),
            "zoning": zoning.strip(),
            "road_width_ft": road_width_ft,
            "water_source": water_source.strip(),
            "electricity": electricity.strip(),
            "highlights": highlights.strip(),
            "description": description.strip(),
            "agent_id": agent_id,
            "latitude": parsed_lat,
            "longitude": parsed_lng,
        }
    )
    return RedirectResponse(url="/portal?created=plot", status_code=303)


def _parse_lakhs(val: Optional[str]) -> Optional[int]:
    if not val or not val.strip():
        return None
    try:
        lakhs = float(val.strip())
        return int(lakhs * 100_000) if lakhs > 0 else None
    except ValueError:
        return None


def _parse_float(val: Optional[str]) -> Optional[float]:
    if not val or not val.strip():
        return None
    try:
        return float(val.strip())
    except ValueError:
        return None


def _parse_flag(val: Optional[str]) -> bool:
    return bool(val and val.strip().lower() in {"1", "true", "on", "yes"})


def _query_filtered_plots(
    database: Database,
    city: Optional[str] = None,
    state: Optional[str] = None,
    land_type: Optional[str] = None,
    max_budget_lakhs: Optional[str] = None,
    min_area_sqft: Optional[str] = None,
    facing: Optional[str] = None,
    corner_only: Optional[str] = None,
    gated_only: Optional[str] = None,
    boundary_only: Optional[str] = None,
    bank_approved_only: Optional[str] = None,
    possession_status: Optional[str] = None,
    seller_type: Optional[str] = None,
    sort_by: str = "recommended",
    q: Optional[str] = None,
) -> list[dict[str, Any]]:
    return database.list_plots(
        city=city or None,
        state=state or None,
        land_type=land_type or None,
        max_price_inr=_parse_lakhs(max_budget_lakhs),
        min_area_sqft=_parse_float(min_area_sqft),
        facing=facing or None,
        corner_only=_parse_flag(corner_only),
        gated_only=_parse_flag(gated_only),
        boundary_only=_parse_flag(boundary_only),
        bank_approved_only=_parse_flag(bank_approved_only),
        possession_status=possession_status or None,
        seller_type=seller_type or None,
        sort_by=sort_by or "recommended",
        q=q or None,
    )


def register_template_filters(templates) -> None:
    templates.env.filters["inr"] = format_inr
    templates.env.filters["md_bold"] = format_markdown_bold
