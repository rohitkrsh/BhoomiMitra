from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.database import Database
from app.models import (
    AdvisorChatRequest,
    ConsultationCreate,
    ConsultationStatusUpdate,
    DocumentTextAnalyzeRequest,
    LandPlotCreate,
    UnitConvertRequest,
)
from app.services.advisor import generate_advisor_response
from app.services.auth import get_current_user
from app.services.calculator import convert_land_area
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
    q: Optional[str] = None,
) -> dict[str, object]:
    plots = _get_db(request).list_plots(
        state=state,
        city=city,
        land_type=land_type,
        max_price_inr=max_price_inr,
        q=q,
    )
    return {"count": len(plots), "items": plots}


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
def api_list_agents(
    request: Request,
    state: Optional[str] = None,
    specialty: Optional[str] = None,
    q: Optional[str] = None,
) -> dict[str, object]:
    agents = _get_db(request).list_agents(state=state, specialty=specialty, q=q)
    return {"count": len(agents), "items": agents}


@router.get("/agents/{agent_id}")
def api_get_agent(request: Request, agent_id: int) -> dict[str, object]:
    agent = _get_db(request).get_agent(agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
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
