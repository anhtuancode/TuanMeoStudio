"""Single-command launcher for TuanMeoStudio Local Web Studio.

Usage:
    python run_studio.py          # Production local (FastAPI serves web/dist on :8000 or fallback :18765)
    python run_studio.py --dev    # Dev mode (FastAPI :8000 + Vite HMR :5173)
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
WEB_DIST = WEB_DIR / "dist"
DEFAULT_PORT = 8000
FALLBACK_PORT = 18765


def probe_studio_health(host: str, port: int, timeout: float = 0.5) -> dict | None:
    """Probe /api/health with a tight timeout; returns parsed JSON dict or None."""
    url = f"http://{host}:{port}/api/health"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8", "replace"))
                if isinstance(data, dict) and data.get("ok"):
                    return data
    except Exception:
        return None
    return None


def _is_port_occupied(host: str, port: int) -> bool:
    try:
        with socket.create_connection((host, port), timeout=0.25):
            return True
    except OSError:
        return False


def resolve_studio_port(host: str, preferred_port: int = DEFAULT_PORT, fallback_port: int = FALLBACK_PORT) -> tuple[str, int]:
    """Return ('already_running', port) if TuanMeoStudio is already live, else ('start', free_port)."""
    for candidate in (preferred_port, fallback_port):
        health = probe_studio_health(host, candidate, timeout=0.5)
        if health and health.get("app") == "tuanmeostudio":
            return ("already_running", candidate)
    if not _is_port_occupied(host, preferred_port):
        return ("start", preferred_port)
    return ("start", fallback_port)


def _open_browser_when_ready(open_url: str, health_host: str, health_port: int, timeout_s: float = 20.0) -> None:
    def _wait_and_open() -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if probe_studio_health(health_host, health_port, timeout=0.4):
                webbrowser.open(open_url)
                return
            time.sleep(0.25)

    threading.Thread(target=_wait_and_open, daemon=True).start()


def _kill_proc(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(proc.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()


def run_dev(host: str, port: int, open_browser: bool) -> int:
    npm_bin = shutil.which("npm.cmd" if os.name == "nt" else "npm") or "npm"
    env = {**os.environ, "STUDIO_PORT": str(port)}
    api_cmd = [sys.executable, "-m", "uvicorn", "api.app:app", "--host", host, "--port", str(port), "--reload"]
    vite_cmd = [npm_bin, "--prefix", str(WEB_DIR), "run", "dev"]

    api_proc = subprocess.Popen(api_cmd, cwd=str(ROOT), env=env)
    vite_proc = subprocess.Popen(vite_cmd, cwd=str(ROOT), env=env)
    if open_browser:
        _open_browser_when_ready("http://127.0.0.1:5173", host, port)

    try:
        while True:
            if api_proc.poll() is not None:
                return api_proc.returncode or 0
            if vite_proc.poll() is not None:
                return vite_proc.returncode or 0
            time.sleep(0.5)
    except KeyboardInterrupt:
        return 0
    finally:
        _kill_proc(vite_proc)
        _kill_proc(api_proc)


def run_prod(host: str, port: int, open_browser: bool) -> int:
    mode, active_port = resolve_studio_port(host, preferred_port=port, fallback_port=FALLBACK_PORT)
    url = f"http://{host}:{active_port}"
    if mode == "already_running":
        print(f"TuanMeoStudio is already running at {url}. Opening browser...", flush=True)
        if open_browser:
            webbrowser.open(url)
        return 0

    if active_port != port:
        print(f"INFO: Port {port} is busy; switching TuanMeoStudio to fallback port {active_port}.", flush=True)
    if not (WEB_DIST / "index.html").is_file():
        print("INFO: web/dist not found. Run 'npm --prefix web run build' first to serve the Web UI.", file=sys.stderr)

    os.environ["STUDIO_PORT"] = str(active_port)
    import uvicorn

    if open_browser:
        _open_browser_when_ready(url, host, active_port)
    uvicorn.run("api.app:app", host=host, port=active_port, log_level="info")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="TuanMeoStudio Local Web Studio")
    parser.add_argument("--dev", action="store_true", help="Run FastAPI (:8000) + Vite HMR (:5173)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    if args.dev:
        return run_dev(args.host, args.port, not args.no_browser)
    return run_prod(args.host, args.port, not args.no_browser)


if __name__ == "__main__":
    raise SystemExit(main())
