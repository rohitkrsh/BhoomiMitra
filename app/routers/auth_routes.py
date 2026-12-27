from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.services.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_DAYS,
    generate_session_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.services.calculator import STATE_STAMP_DUTY

router = APIRouter(tags=["BhoomiMitra Auth & Buyer Dashboard"])


def _safe_next_url(next_url: str, default_url: str) -> str:
    candidate = (next_url or "").strip()
    if candidate.startswith("/") and not candidate.startswith("//"):
        return candidate
    return default_url


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = "", error: str = "") -> HTMLResponse:
    current_user = get_current_user(request)
    if current_user:
        target = "/portal" if current_user["role"] == "agent" else "/dashboard"
        return RedirectResponse(url=target, status_code=303)  # type: ignore[return-value]
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "active_nav": "login",
            "current_user": None,
            "next_url": next,
            "error": error,
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    next_url: str = Form(default=""),
):
    database = request.app.state.db
    user = database.get_user_by_email(email)
    if not user or not verify_password(password, str(user["password_hash"])):
        return request.app.state.templates.TemplateResponse(
            request=request,
            name="login.html",
            status_code=401,
            context={
                "active_nav": "login",
                "current_user": None,
                "next_url": next_url,
                "error": "Invalid email or password. Try one of the demo accounts below.",
                "prefill_email": email,
            },
        )

    token = generate_session_token()
    database.create_session(int(user["id"]), token, ttl_days=SESSION_TTL_DAYS)
    default_target = "/portal" if user["role"] == "agent" else "/dashboard"
    redirect_to = _safe_next_url(next_url, default_target)
    resp = RedirectResponse(url=redirect_to, status_code=303)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_DAYS * 86400,
    )
    return resp


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, role: str = "buyer") -> HTMLResponse:
    current_user = get_current_user(request)
    if current_user:
        target = "/portal" if current_user["role"] == "agent" else "/dashboard"
        return RedirectResponse(url=target, status_code=303)  # type: ignore[return-value]
    selected_role = "agent" if role == "agent" else "buyer"
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="register.html",
        context={
            "active_nav": "register",
            "current_user": None,
            "selected_role": selected_role,
            "states": list(STATE_STAMP_DUTY.keys()),
            "error": "",
        },
    )


@router.post("/register")
def register_submit(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    phone: str = Form(default=""),
    password: str = Form(...),
    role: str = Form("buyer"),
    city: str = Form(default="Pune"),
    state: str = Form(default="Maharashtra"),
):
    database = request.app.state.db
    clean_role = "agent" if role == "agent" else "buyer"
    clean_email = email.strip().lower()

    if len(password) < 6:
        return request.app.state.templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={
                "active_nav": "register",
                "current_user": None,
                "selected_role": clean_role,
                "states": list(STATE_STAMP_DUTY.keys()),
                "error": "Password must be at least 6 characters long.",
            },
        )

    if database.get_user_by_email(clean_email):
        return request.app.state.templates.TemplateResponse(
            request=request,
            name="register.html",
            status_code=400,
            context={
                "active_nav": "register",
                "current_user": None,
                "selected_role": clean_role,
                "states": list(STATE_STAMP_DUTY.keys()),
                "error": "An account with this email already exists. Please sign in.",
            },
        )

    user = database.create_user(
        name=name,
        email=clean_email,
        phone=phone,
        password_hash=hash_password(password),
        role=clean_role,
        city=city,
        state=state,
    )
    token = generate_session_token()
    database.create_session(int(user["id"]), token, ttl_days=SESSION_TTL_DAYS)
    target = "/portal" if clean_role == "agent" else "/dashboard"
    resp = RedirectResponse(url=target, status_code=303)
    resp.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_DAYS * 86400,
    )
    return resp


@router.post("/logout")
def logout_submit(request: Request) -> RedirectResponse:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        request.app.state.db.delete_session(token)
    resp = RedirectResponse(url="/", status_code=303)
    resp.delete_cookie(SESSION_COOKIE_NAME)
    return resp


@router.get("/dashboard", response_class=HTMLResponse)
def buyer_dashboard(request: Request):
    current_user = get_current_user(request)
    if not current_user:
        return RedirectResponse(url="/login?next=/dashboard", status_code=303)

    database = request.app.state.db
    uid = int(current_user["id"])
    saved_plots = database.list_saved_plots(uid)
    consultations = database.list_consultations(user_id=uid, buyer_email=str(current_user["email"]))
    doc_scans = database.list_document_analyses(user_id=uid, limit=6)
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "active_nav": "dashboard",
            "current_user": current_user,
            "saved_plots": saved_plots,
            "saved_plot_ids": {int(p["id"]) for p in saved_plots},
            "consultations": consultations,
            "doc_scans": doc_scans,
        },
    )


@router.post("/partials/plots/{plot_id}/save", response_class=HTMLResponse)
def toggle_save_plot(request: Request, plot_id: int) -> HTMLResponse:
    current_user = get_current_user(request)
    if not current_user:
        return HTMLResponse(
            '<a href="/login?next=/plots/'
            + str(plot_id)
            + '" class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 hover:bg-amber-100 transition">Sign in to Shortlist</a>'
        )
    database = request.app.state.db
    is_saved = database.toggle_saved_plot(int(current_user["id"]), plot_id)
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="partials/save_plot_btn.html",
        context={"plot_id": plot_id, "is_saved": is_saved},
    )
