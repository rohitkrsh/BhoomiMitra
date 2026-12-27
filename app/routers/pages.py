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
from app.services.calculator import STATE_STAMP_DUTY, UNIT_TO_SQFT, convert_land_area, format_inr
from app.services.doc_analyzer import analyze_land_document, extract_text_from_upload

router = APIRouter(tags=["BhoomiMitra Pages"])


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
            "lat": p.get("latitude", 20.5937),
            "lng": p.get("longitude", 78.9629),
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
            "states": database.list_distinct_states(),
            "land_types": database.list_distinct_land_types(),
        },
    )


@router.get("/plots", response_class=HTMLResponse)
def plots_page(
    request: Request,
    state: Optional[str] = None,
    land_type: Optional[str] = None,
    max_budget_lakhs: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    max_price_inr = _parse_lakhs(max_budget_lakhs)
    plots = database.list_plots(
        state=state or None,
        land_type=land_type or None,
        max_price_inr=max_price_inr,
        q=q or None,
    )
    return _render(
        request,
        "plots.html",
        {
            "active_nav": "plots",
            "plots": plots,
            "plots_map_json": _plots_to_map_json(plots),
            "states": database.list_distinct_states(),
            "land_types": database.list_distinct_land_types(),
            "selected_state": state or "",
            "selected_land_type": land_type or "",
            "selected_budget": max_budget_lakhs or "",
            "search_query": q or "",
        },
    )


@router.get("/partials/plots", response_class=HTMLResponse)
def partial_plots(
    request: Request,
    state: Optional[str] = None,
    land_type: Optional[str] = None,
    max_budget_lakhs: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    max_price_inr = _parse_lakhs(max_budget_lakhs)
    plots = database.list_plots(
        state=state or None,
        land_type=land_type or None,
        max_price_inr=max_price_inr,
        q=q or None,
    )
    return _render(
        request,
        "partials/plot_cards.html",
        {
            "plots": plots,
            "plots_map_json": _plots_to_map_json(plots),
            "sync_map": True,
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
        state=str(plot["state"]),
    )
    related_plots = [
        p for p in database.list_plots(state=str(plot["state"])) if p["id"] != plot["id"]
    ][:2]
    return _render(
        request,
        "plot_detail.html",
        {
            "active_nav": "plots",
            "plot": plot,
            "agent": agent,
            "duty_estimate": duty_estimate,
            "related_plots": related_plots,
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
        state=str(plot["state"]),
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


@router.get("/agents", response_class=HTMLResponse)
def agents_page(
    request: Request,
    state: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    agents = database.list_agents(state=state or None, q=q or None)
    return _render(
        request,
        "agents.html",
        {
            "active_nav": "agents",
            "agents": agents,
            "all_agents": database.list_agents(),
            "states": database.list_distinct_states(),
            "selected_state": state or "",
            "search_query": q or "",
        },
    )


@router.get("/partials/agents", response_class=HTMLResponse)
def partial_agents(
    request: Request,
    state: Optional[str] = None,
    q: Optional[str] = None,
) -> HTMLResponse:
    database = _get_db(request)
    agents = database.list_agents(state=state or None, q=q or None)
    return _render(request, "partials/agent_cards.html", {"agents": agents, "active_nav": "agents"})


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
            "states": database.list_distinct_states(),
            "initial_reply": initial_reply,
            "suggested_prompts": [
                "I want to buy a residential plot in Pune under ₹75 Lakh. What legal checks do I need?",
                "How do I verify 7/12 Utara, 30-year EC, and Collector NA order before paying token money?",
                "Compare buying agricultural land in Karnataka vs Maharashtra for a weekend farmhouse.",
                "What are the stamp duty and registration costs for a ₹65 Lakh plot in Bengaluru?",
                "Find HMDA approved plots near Hyderabad under ₹50 Lakh and tell me red flags to avoid.",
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
        "MAHARASHTRA 7/12 UTARA (SATBARA) & COLLECTOR NA ORDER SUMMARY\n"
        "Village: Marunji, Taluka: Mulshi, District: Pune\n"
        "Survey No: 142/2/B | Plot No: 18 | Area: 2,178 sq.ft (2 Guntha)\n"
        "Occupancy Type: Bhogvatadar Class-1 (Freehold Clear Title)\n"
        "Approval: PMRDA Sanctioned Layout & Final Collector NA Order; MahaRERA P52100051290\n"
        "Encumbrance: 30-Year Form 16 Nil Encumbrance Certificate verified. Mojani Survey Map demarcated.\n"
        "Consideration Value: ₹68,00,000"
    )
    sample_risky = (
        "DRAFT AGREEMENT TO SELL — INFORMAL GRAM PANCHAYAT LAYOUT\n"
        "Survey No: 88/4 | Area: 1,500 sq.ft | Value: Rs. 24,00,000\n"
        "Executed by General Power of Attorney (GPA holder) on behalf of ancestral property with undivided share and minor share pending legal heirs release.\n"
        "Remarks on 7/12 Itar Hakka: Class-2 restricted tenure, active Bank Loan pending (equitable mortgage), and civil suit litigation / court stay noted near lake FTL buffer."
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
            error_msg = "Please upload a .pdf or .txt land document (7/12, EC, Patta, Sale Deed, or NA Order)."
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
        value=2.0,
        from_unit="guntha",
        price_per_sqft=3100.0,
        state="Maharashtra",
    )
    checklist_items = [
        {"id": "ror", "title": "Verify Record of Rights (7/12 Utara / RTC Pahani / Patta / Khatauni)", "detail": "Confirm current owner's name, exact survey extent, and zero pending court/bank remarks."},
        {"id": "ec30", "title": "Pull 30-Year Encumbrance Certificate (EC)", "detail": "Verify nil active mortgage, lien, or double registration from the Sub-Registrar office."},
        {"id": "mother_deed", "title": "Trace 30-Year Unbroken Mother Deed Chain", "detail": "Verify every prior Sale Deed, Partition Deed, Gift Deed, and legal-heir release deed."},
        {"id": "na_zoning", "title": "Confirm Master Plan Zoning & NA / DC / NALA Conversion", "detail": "Ensure residential/commercial construction is legally permitted and outside green-belt/FTL buffers."},
        {"id": "rera_layout", "title": "Check RERA & Local Town Planning Approval (PMRDA/BMRDA/HMDA/DTCP)", "detail": "Verify sanctioned layout map, open-space gift deed, and RERA registration number."},
        {"id": "survey_road", "title": "Physical Boundary Survey (Mojani / 11E / FMB) & Road Access", "detail": "Match physical plot dimensions to government sketch and confirm legal public road access."},
        {"id": "tax_notice", "title": "Latest Tax Receipts & Advocate Public Notice", "detail": "Obtain property/land tax paid receipts and publish a 15-day advocate notice before final registry."},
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
            "checklist_items": checklist_items,
        },
    )


@router.post("/partials/tools/convert", response_class=HTMLResponse)
def partial_convert_units(
    request: Request,
    value: float = Form(...),
    from_unit: str = Form("sqft"),
    price_per_sqft: str = Form(default=""),
    state: str = Form("Maharashtra"),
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
            "agents": database.list_agents(),
            "plots": database.list_plots(),
            "states": list(STATE_STAMP_DUTY.keys()),
            "land_types": [
                "NA Approved Plot",
                "Residential Plot",
                "Agricultural Land",
                "Farmhouse Land",
                "Commercial Land",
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
        raise HTTPException(status_code=403, detail="Agent login required to update lead status")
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
    state: str = Form(...),
    city: str = Form(...),
    locality: str = Form(...),
    land_type: str = Form(...),
    area_sqft: float = Form(...),
    area_display: str = Form(...),
    price_inr: int = Form(...),
    rera_id: str = Form(default="Verification In Progress"),
    title_status: str = Form(default="Clear Title • 30-Yr EC Checked"),
    zoning: str = Form(default="Residential (R-Zone)"),
    road_width_ft: int = Form(default=30),
    water_source: str = Form(default="Borewell & Municipal Line"),
    electricity: str = Form(default="3-Phase Available"),
    highlights: str = Form(default="Clear road access, Survey demarcated"),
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
            "state": state.strip(),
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


def register_template_filters(templates) -> None:
    templates.env.filters["inr"] = format_inr
    templates.env.filters["md_bold"] = format_markdown_bold
