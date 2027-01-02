"""Persistent local queue for reviewed history episodes."""
import contextlib
import json
import time
import uuid

from history_studio import dump, fingerprint
from render_short import render_lock


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def entries(root):
    rows = []
    for path in root.glob("*/batch.json"):
        state = read(path.parent / "state.json")
        row = {**read(path), **state, "job": path.parent.name}
        if row["state"] == "running":
            log = path.parent / "progress.log"
            if log.exists():
                with log.open("rb") as f:
                    f.seek(max(0, f.seek(0, 2) - 600))
                    row["progress"] = (f.read().decode("utf8", "replace").splitlines() or ["Đang khởi động"])[-1]
        rows.append(row)
    return sorted(rows, key=lambda row: row["order"])


def enqueue(root, drafts):
    root.mkdir(exist_ok=True, parents=True)
    existing = {row["signature"]: row["job"] for row in entries(root) if row["state"] != "cancelled"}
    ids = []
    for draft in drafts:
        signature = fingerprint(draft)
        if signature not in existing:
            job = uuid.uuid4().hex[:20]
            folder = root / job
            folder.mkdir()
            dump(folder / "draft.json", draft)
            dump(folder / "state.json", {"state": "queued"})
            dump(folder / "batch.json", dict(signature=signature, order=time.time_ns(), title=draft["title"],
                 seconds=draft["seconds"], minutes=draft["minutes"], voice=(draft["voice_profile"] or {}).get("voice", "Thanh Bình")))
            existing[signature] = job
        ids.append(existing[signature])
    return ids


def run(root, render):
    with render_lock(root):
        attempted = set()
        while True:
            if (root / "paused").exists():
                break
            row = next((entry for entry in entries(root)
                        if entry["state"] in ("queued","running") and entry["job"] not in attempted), None)
            if row is None:
                break
            folder = root / row["job"]
            attempted.add(row["job"])
            with render_lock(folder):
                if read(folder / "state.json")["state"] not in ("queued","running"):
                    continue
                dump(folder / "state.json", {"state": "running"})
            try:
                with (folder / "progress.log").open("w", encoding="utf8") as log:
                    with contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
                        render(folder)
            except Exception as error:
                dump(folder / "state.json", {"state": "error", "message": str(error)[:550]})
