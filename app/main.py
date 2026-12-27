from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import APP_NAME, STATIC_DIR, TEMPLATES_DIR
from app.database import Database, db as default_db
from app.routers.api import router as api_router
from app.routers.auth_routes import router as auth_router
from app.routers.pages import register_template_filters, router as pages_router
from app.seed import seed_database


def create_app(database: Database | None = None) -> FastAPI:
    active_db = database or default_db

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        seed_database(active_db)
        yield

    application = FastAPI(
        title=f"{APP_NAME} — Gaya & Bihar Land Advisory & Verified Plots",
        description="Real estate platform focused on Gaya, Bodh Gaya, and Bihar — combining Bihar RERA Land Advisors, AI land due-diligence, interactive map discovery, and Jamabandi/Khatiyan PDF analysis.",
        version="2.0.0",
        lifespan=lifespan,
    )

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    register_template_filters(templates)

    application.state.db = active_db
    application.state.templates = templates

    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    application.include_router(auth_router)
    application.include_router(pages_router)
    application.include_router(api_router)
    return application


app = create_app()
