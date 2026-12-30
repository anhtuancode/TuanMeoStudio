"""FastAPI application factory for TuanMeoStudio Local Web Studio."""
from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from api.db import JobDB
from api.job_manager import JobManager
from api.paths import StudioPaths, safe_resolve
from api.publish_scheduler import PublishScheduler
from api.routes import library, dashboard, jobs, multichannel, projects, settings, styles, threads, youtube
from api.version import APP_VERSION


def create_app(
    paths: StudioPaths | None = None,
    job_manager: JobManager | None = None,
) -> FastAPI:
    studio_paths = paths or StudioPaths()
    db = job_manager.db if job_manager is not None else JobDB(studio_paths.db_path)
    manager = job_manager or JobManager(db=db, paths=studio_paths, render_concurrency=1)
    scheduler = PublishScheduler(db=db, job_manager=manager, interval_sec=60.0)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        manager.startup()
        scheduler.start()
        try:
            yield
        finally:
            scheduler.stop()
            manager.shutdown()

    app = FastAPI(title="TuanMeoStudio Local Web Studio", version=APP_VERSION, lifespan=lifespan)
    app.state.paths = studio_paths
    app.state.db = db
    app.state.job_manager = manager
    app.state.scheduler = scheduler
    app.state.oauth_states = set()
    app.state.oauth_verifiers = {}

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5173",
            "http://localhost:5173",
            "http://127.0.0.1:8000",
            "http://localhost:8000",
        ],
        allow_origin_regex=r"^(http://(127\.0\.0\.1|localhost)(:\d+)?|chrome-extension://[a-z0-9]+)$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(styles.router)
    app.include_router(projects.router)
    from api.routes import director
    app.include_router(director.router)
    app.include_router(library.router)
    app.include_router(jobs.router)
    app.include_router(settings.router)
    app.include_router(youtube.router)
    app.include_router(dashboard.router)
    app.include_router(threads.router)
    app.include_router(multichannel.router)

    @app.get("/api/health")
    def health():
        return {"ok": True, "version": APP_VERSION, "render_concurrency": manager.render_concurrency, "cafe_3d": True, "stage3d": True}

    @app.get("/api/health/preflight")
    def health_preflight(channel_id: str | None = None, require_youtube: bool = True):
        from preflight import preflight_check

        return preflight_check(
            channel_id=channel_id,
            require_youtube=require_youtube,
            db=db,
            projects_dir=studio_paths.projects_dir,
        )

    dist_dir = studio_paths.web_dist
    if dist_dir.is_dir() and (dist_dir / "index.html").is_file():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="web-assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        def spa_fallback(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="Not found")
            if full_path:
                try:
                    candidate = safe_resolve(dist_dir, full_path)
                    if candidate.is_file():
                        return FileResponse(candidate)
                except ValueError:
                    raise HTTPException(status_code=400, detail="Invalid path")
            return FileResponse(dist_dir / "index.html")

    return app


app = create_app()
