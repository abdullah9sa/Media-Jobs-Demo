import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .api import routes_health, routes_jobs
from .config import get_settings
from .database import create_tables


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)

    app = FastAPI(title="Media Jobs Service", version="0.1.0")

    # API routers
    app.include_router(routes_jobs.router)
    app.include_router(routes_health.router)

    # Serve frontend index at root (/) as the default page.
    base_dir = Path(__file__).resolve().parents[2]
    frontend_dir = base_dir / "frontend"
    frontend_index = frontend_dir / "index.html"
    webhook_page = frontend_dir / "webhook.html"

    app.mount(
        "/frontend",
        StaticFiles(directory=frontend_dir),
        name="frontend",
    )

    @app.get("/", include_in_schema=False)
    async def root() -> FileResponse:
        return FileResponse(frontend_index)

    @app.get("/webhook-tester", include_in_schema=False)
    async def webhook_tester() -> FileResponse:
        return FileResponse(webhook_page)

    @app.on_event("startup")
    async def startup_event() -> None:
        await create_tables()

    return app


app = create_app()

