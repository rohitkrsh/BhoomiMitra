from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.database import Database
from app.models import (
    AdvisorChatRequest,
    ConsultationCreate,
    ConsultationStatusUpdate,
    DocumentTextAnalyzeRequest,
    EmiCalculateRequest,
    LandPlotCreate,
    LandSubmissionCreate,
    UnitConvertRequest,
)
from app.services.advisor import generate_advisor_response
from app.services.auth import get_current_user
from app.services.calculator import calculate_plot_emi, convert_land_area
from app.services.doc_analyzer import analyze_land_document, extract_text_from_upload

router = APIRouter(prefix="/api", tags=["BhoomiMitra API"])


def _get_db(request: Request) -> Database:
    return request.app.state.db


@router.get("/health")
def health_check(request: Request) -> dict[str, object]:
    stats = _get_db(request).get_dashboard_stats()
    return {"status": "ok", "service": "BhoomiMitra", "stats": stats}


@router.get("/me")
def api_me(request: Request) -> dict[str, object]:
    user = get_current_user(request)
    if not user:
        return {"authenticated": False, "user": None}
    safe_user = {k: v for k, v in user.items() if k != "password_hash"}
    return {"authenticated": True, "user": safe_user}


@router.get("/plots")
def api_list_plots(
    request: Request,
    state: Optional[str] = None,
    city: Optional[str] = None,
    land_type: Optional[str] = None,
    max_price_inr: Optional[int] = None,
    min_area_sqft: Optional[float] = None,
    facing: Optional[str] = None,
    corner_only: bool = False,
    gated_only: bool = False,
    boundary_only: bool = False,
    bank_approved_only: bool = False,
    possession_status: Optional[str] = None,
    seller_type: Optional[str] = None,
    sort_by: str = "recommended",
    q: Optional[str] = None,
) -> dict[str, object]:
    plots = _get_db(request).list_plots(
        state=state,
        city=city,
        land_type=land_type,
        max_price_inr=max_price_inr,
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
    return {"count": len(plots), "items": plots}


@router.get("/plots/compare")
def api_compare_plots(request: Request, ids: str = "") -> dict[str, object]:
    plot_ids = [int(x.strip()) for x in ids.split(",") if x.strip().isdigit()]
    items = _get_db(request).get_plots_by_ids(plot_ids)
    return {"count": len(items), "items": items}


@router.get("/plots/{plot_id}")
def api_get_plot(request: Request, plot_id: int) -> dict[str, object]:
    plot = _get_db(request).get_plot(plot_id)
    if not plot:
        raise HTTPException(status_code=404, detail="Land plot not found")
    return plot


@router.post("/plots", status_code=201)
def api_create_plot(request: Request, payload: LandPlotCreate) -> dict[str, object]:
    database = _get_db(request)
    if not database.get_agent(payload.agent_id):
        raise HTTPException(status_code=400, detail="Assigned agent_id does not exist")
    return database.create_plot(payload.model_dump())


@router.get("/agents")
@router.get("/advisors")
def api_list_agents(
    request: Request,
    state: Optional[str] = None,
    city: Optional[str] = None,
    specialty: Optional[str] = None,
    q: Optional[str] = None,
) -> dict[str, object]:
    agents = _get_db(request).list_agents(state=state, city=city, specialty=specialty, q=q)
    return {"count": len(agents), "items": agents}


@router.get("/agents/{agent_id}")
@router.get("/advisors/{agent_id}")
def api_get_agent(request: Request, agent_id: int) -> dict[str, object]:
    agent = _get_db(request).get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Land advisor not found")
    return agent


@router.get("/consultations")
def api_list_consultations(request: Request) -> dict[str, object]:
    items = _get_db(request).list_consultations()
    return {"count": len(items), "items": items}


@router.post("/consultations", status_code=201)
def api_create_consultation(request: Request, payload: ConsultationCreate) -> dict[str, object]:
    data = payload.model_dump()
    user = get_current_user(request)
    if user:
        data["user_id"] = int(user["id"])
    return _get_db(request).create_consultation(data)


@router.patch("/consultations/{consultation_id}")
def api_update_consultation(
    request: Request,
    consultation_id: int,
    payload: ConsultationStatusUpdate,
) -> dict[str, object]:
    updated = _get_db(request).update_consultation_status(consultation_id, payload.status)
    if not updated:
        raise HTTPException(status_code=404, detail="Consultation not found")
    return updated


@router.post("/advisor/chat")
def api_advisor_chat(request: Request, payload: AdvisorChatRequest) -> dict[str, object]:
    return generate_advisor_response(
        database=_get_db(request),
        message=payload.message,
        explicit_state=payload.state,
        budget_lakhs=payload.budget_lakhs,
    )


@router.post("/tools/convert")
def api_convert_units(payload: UnitConvertRequest) -> dict[str, object]:
    return convert_land_area(
        value=payload.value,
        from_unit=payload.from_unit,
        price_per_sqft=payload.price_per_sqft,
        state=payload.state,
    )


@router.post("/tools/emi")
def api_calculate_emi(payload: EmiCalculateRequest) -> dict[str, object]:
    return calculate_plot_emi(
        property_price_inr=payload.property_price_inr,
        down_payment_pct=payload.down_payment_pct,
        interest_rate_pct=payload.interest_rate_pct,
        tenure_years=payload.tenure_years,
    )


@router.get("/land-submissions")
def api_list_land_submissions(request: Request) -> dict[str, object]:
    items = _get_db(request).list_land_submissions()
    return {"count": len(items), "items": items}


@router.post("/land-submissions", status_code=201)
def api_create_land_submission(
    request: Request,
    payload: LandSubmissionCreate,
) -> dict[str, object]:
    return _get_db(request).create_land_submission(payload.model_dump())


@router.post("/documents/analyze")
async def api_analyze_document_upload(
    request: Request,
    file: UploadFile = File(...),
) -> dict[str, object]:
    filename = file.filename or "uploaded-document.pdf"
    if not filename.lower().endswith((".pdf", ".txt")):
        raise HTTPException(status_code=400, detail="Only .pdf and .txt land documents are supported.")
    raw_bytes = await file.read()
    if len(raw_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Document exceeds 10 MB upload limit.")
    text, page_count = extract_text_from_upload(filename, raw_bytes)
    report = analyze_land_document(filename=filename, text=text, page_count=page_count)
    user = get_current_user(request)
    saved = _get_db(request).save_document_analysis(report, user_id=int(user["id"]) if user else None)
    return {"analysis_id": saved["id"], "report": report}


@router.post("/documents/analyze-text")
def api_analyze_document_text(
    request: Request,
    payload: DocumentTextAnalyzeRequest,
) -> dict[str, object]:
    report = analyze_land_document(filename=payload.filename, text=payload.text, page_count=1)
    user = get_current_user(request)
    saved = _get_db(request).save_document_analysis(report, user_id=int(user["id"]) if user else None)
    return {"analysis_id": saved["id"], "report": report}


@router.get("/documents/history")
def api_document_history(request: Request) -> dict[str, object]:
    user = get_current_user(request)
    items = _get_db(request).list_document_analyses(
        user_id=int(user["id"]) if user else None,
        limit=10,
    )
    return {"count": len(items), "items": items}
