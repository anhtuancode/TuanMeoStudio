"""FastAPI application factory for TuanMeoStudio Local Web Studio."""
from __future__ import annotations

from contextlib import asynccontextmanager
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from api.db import JobDB
from api.job_manager import JobManager
from api.paths import StudioPaths, safe_resolve
from api.publish_scheduler import PublishScheduler
from api.routes import library, dashboard, jobs, multichannel, projects, settings, styles, threads, youtube
from api.version import APP_VERSION


_HEALTH_PNA_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Private-Network": "true",
}


class _HealthPNAMiddleware(BaseHTTPMiddleware):
    """Isolated CORS + Chrome PNA/LNA headers strictly for /api/health (never allow credentials)."""

    async def dispatch(self, request: Request, call_next):
        if request.url.path == "/api/health":
            if request.method == "OPTIONS":
                return Response(status_code=204, headers=_HEALTH_PNA_HEADERS)
            if request.method == "GET":
                response = await call_next(request)
                for k, v in _HEALTH_PNA_HEADERS.items():
                    response.headers[k] = v
                if "access-control-allow-credentials" in response.headers:
                    del response.headers["access-control-allow-credentials"]
                return response
        return await call_next(request)


def _ensure_ffmpeg_in_path() -> str | None:
    """Resolve FFmpeg once (incl. WinGet install) and prepend its folder to PATH for child processes."""
    try:
        from render_short import find_binary

        ff_path = Path(find_binary("ffmpeg"))
        bin_dir = str(ff_path.parent)
        cur_path = os.environ.get("PATH", "")
        parts = [p for p in cur_path.split(os.pathsep) if p]
        if not any(os.path.normcase(p) == os.path.normcase(bin_dir) for p in parts):
            os.environ["PATH"] = bin_dir + (os.pathsep + cur_path if cur_path else "")
        return str(ff_path)
    except Exception:
        return None


def create_app(
    paths: StudioPaths | None = None,
    job_manager: JobManager | None = None,
) -> FastAPI:
    _ensure_ffmpeg_in_path()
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
    app.add_middleware(_HealthPNAMiddleware)

    from api.routes import history
    from api.routes import voice
    app.include_router(voice.router)
    app.include_router(history.router)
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
        from phase2_common import env
        active_port = int(os.environ.get("STUDIO_PORT") or 8000)
        return {"ok": True, "app": "tuanmeostudio", "port": active_port, "version": APP_VERSION,
                "render_concurrency": manager.render_concurrency,
                "cafe_3d": True, "stage3d": True, "survival": env("STUDIO_SURVIVAL") != "0",
                "survival_writer": bool(env("SURVIVAL_FREE_GEMINI_MODEL") and env("GEMINI_API_KEY")),
                "survival_cloud": env("SURVIVAL_FREE_CLOUDFLARE") == "1"}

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
