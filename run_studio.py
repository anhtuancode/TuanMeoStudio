"""Single-command launcher for TuanMeoStudio Local Web Studio.

Usage:
    python run_studio.py          # Production local (FastAPI serves web/dist on :8000)
    python run_studio.py --dev    # Dev mode (FastAPI :8000 + Vite HMR :5173)
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WEB_DIR = ROOT / "web"
WEB_DIST = WEB_DIR / "dist"


def _open_browser_later(url: str, delay: float = 1.5) -> None:
    def _go():
        time.sleep(delay)
        webbrowser.open(url)

    threading.Thread(target=_go, daemon=True).start()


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
    api_cmd = [sys.executable, "-m", "uvicorn", "api.app:app", "--host", host, "--port", str(port), "--reload"]
    vite_cmd = [npm_bin, "--prefix", str(WEB_DIR), "run", "dev"]

    api_proc = subprocess.Popen(api_cmd, cwd=str(ROOT))
    vite_proc = subprocess.Popen(vite_cmd, cwd=str(ROOT))
    if open_browser:
        _open_browser_later("http://127.0.0.1:5173", delay=2.0)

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
    if not (WEB_DIST / "index.html").is_file():
        print("INFO: web/dist not found. Run 'npm --prefix web run build' first to serve the Web UI.", file=sys.stderr)
    import uvicorn

    url = f"http://{host}:{port}"
    if open_browser:
        _open_browser_later(url, delay=1.2)
    uvicorn.run("api.app:app", host=host, port=port, log_level="info")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="TuanMeoStudio Local Web Studio")
    parser.add_argument("--dev", action="store_true", help="Run FastAPI (:8000) + Vite HMR (:5173)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    if args.dev:
        return run_dev(args.host, args.port, not args.no_browser)
    return run_prod(args.host, args.port, not args.no_browser)


if __name__ == "__main__":
    raise SystemExit(main())
