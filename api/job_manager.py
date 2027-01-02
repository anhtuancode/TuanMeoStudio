"""Background job queue with render_concurrency=1, safe process-tree cancel, and SSE stream."""
from __future__ import annotations

import asyncio
import json
import os
import queue
import signal
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Callable

from api.db import JobDB, ScheduleConflict, utc_now
from api.paths import StudioPaths
from error_translator import translate_error


def terminate_process_tree(pid: int | None, proc: subprocess.Popen | None = None) -> None:
    """Terminate a subprocess and all of its child processes (FFmpeg/Node) safely."""
    if pid:
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        else:
            try:
                os.killpg(os.getpgid(pid), signal.SIGKILL)
            except OSError:
                pass
    if proc is not None and proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass


class JobManager:
    """SQLite-backed job queue enforcing render_concurrency=1."""

    def __init__(
        self,
        db: JobDB,
        paths: StudioPaths,
        render_concurrency: int = 1,
        command_builder: Callable[[dict[str, Any]], list[str]] | None = None,
    ):
        self.db = db
        self.paths = paths
        self.render_concurrency = max(1, int(render_concurrency))
        self.upload_concurrency = 1
        self._render_sem = threading.Semaphore(self.render_concurrency)
        self._upload_sem = threading.Semaphore(self.upload_concurrency)
        self._general_sem = threading.Semaphore(2)
        self._command_builder = command_builder or self._default_build_command

        self._lock = threading.Lock()
        self._project_locks: dict[str, threading.Lock] = {}
        self._active_procs: dict[str, subprocess.Popen] = {}
        self._external_procs: dict[str, tuple[subprocess.Popen, dict[str, Any]]] = {}
        self._cancelled_ids: set[str] = set()
        self._subscribers: set[queue.Queue[dict[str, Any]]] = set()
        self._shutdown = False
        self._workers: set[threading.Thread] = set()

    def startup(self) -> int:
        res = self.db.recover_stale_jobs(max_retries=2)
        for jid in res["requeued"]:
            self._start_worker(jid)
        return len(res["requeued"]) + len(res["exhausted"])

    def shutdown(self) -> None:
        self._shutdown = True
        with self._lock:
            workers = list(self._workers)
            items = list(self._active_procs.items())
            ext_items = list(self._external_procs.items())
            self._active_procs.clear()
            self._external_procs.clear()
        for job_id, proc in items:
            terminate_process_tree(proc.pid, proc)
            self.db.update_job(job_id, status="INTERRUPTED", pid=None, finished_at=utc_now())
        for _key, (proc, _meta) in ext_items:
            terminate_process_tree(getattr(proc, "pid", None), proc)
        for worker in workers:
            worker.join(timeout=3)

    def acquire_render_slot(self, timeout: float = 0.0) -> bool:
        """Acquire a shared render_concurrency slot (used by external workers like history_worker)."""
        if timeout <= 0:
            return self._render_sem.acquire(blocking=False)
        return self._render_sem.acquire(timeout=timeout)

    def release_render_slot(self) -> None:
        self._render_sem.release()

    def track_external_render(
        self,
        key: str,
        proc: subprocess.Popen,
        *,
        title: str = "Miêu Sử Quán",
        stage: str = "history_render",
        holds_slot: bool = True,
    ) -> None:
        """Register an external render subprocess for shutdown cleanup, SSE updates, and /api/jobs visibility."""
        now = utc_now()
        meta: dict[str, Any] = {
            "id": f"ext_{key}",
            "kind": "history",
            "project_slug": title,
            "stage": stage,
            "params": {"history": True, "title": title},
            "status": "RUNNING",
            "progress_pct": 10,
            "pid": getattr(proc, "pid", None),
            "error": None,
            "error_code": "",
            "user_message_vi": "",
            "suggested_action": "",
            "recoverable": 1,
            "retry_count": 0,
            "director_skill": "mieu-su-quan",
            "hook_type": "",
            "logs": f"Đang dựng Miêu Sử Quán: {title}",
            "created_at": now,
            "started_at": now,
            "finished_at": None,
        }
        with self._lock:
            self._external_procs[key] = (proc, meta)
        self._emit(meta, f"Đang dựng Miêu Sử Quán: {title}")

        def _watch() -> None:
            rc: int | None = None
            try:
                if hasattr(proc, "wait"):
                    rc = proc.wait()
            except Exception:
                rc = 1
            finally:
                with self._lock:
                    self._external_procs.pop(key, None)
                if holds_slot:
                    try:
                        self._render_sem.release()
                    except ValueError:
                        pass
                done_meta = {
                    **meta,
                    "status": "DONE" if rc == 0 else "FAILED",
                    "progress_pct": 100 if rc == 0 else meta["progress_pct"],
                    "finished_at": utc_now(),
                }
                self._emit(done_meta, "Hoàn tất dựng Miêu Sử Quán" if rc == 0 else "Dựng Miêu Sử Quán bị gián đoạn")

        t = threading.Thread(target=_watch, daemon=True)
        with self._lock:
            self._workers = {w for w in self._workers if w.is_alive()}
            self._workers.add(t)
        t.start()

    def list_external_jobs(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                dict(meta)
                for proc, meta in self._external_procs.values()
                if proc.poll() is None
            ]

    def _start_worker(self, job_id: str) -> None:
        worker = threading.Thread(target=self._run_worker, args=(job_id,), daemon=True)
        with self._lock:
            self._workers = {t for t in self._workers if t.is_alive()}
            self._workers.add(worker)
            worker.start()

    def subscribe(self) -> queue.Queue[dict[str, Any]]:
        q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.add(q)
        return q

    def unsubscribe(self, q: queue.Queue[dict[str, Any]]) -> None:
        with self._lock:
            self._subscribers.discard(q)

    def publish(self, event: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        for q in subs:
            try:
                q.put_nowait(event)
            except queue.Full:
                try:
                    q.get_nowait()
                    q.put_nowait(event)
                except queue.Empty:
                    pass

    def _emit(self, job: dict[str, Any], log_line: str = "") -> None:
        self.publish(
            {
                "job_id": job["id"],
                "kind": job["kind"],
                "project_slug": job.get("project_slug"),
                "stage": job.get("stage"),
                "status": job["status"],
                "progress_pct": job.get("progress_pct", 0),
                "log_line": log_line,
                "error": job.get("error"),
                "error_code": job.get("error_code") or "",
                "user_message_vi": job.get("user_message_vi") or "",
                "suggested_action": job.get("suggested_action") or "",
            }
        )

    def enqueue_publish(
        self,
        sched: dict[str, Any],
        *,
        auto_sync_multichannel: bool | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "channel_id": sched["channel_id"],
            "mode": sched.get("mode") or "private_draft",
            "schedule_id": sched["id"],
            "allow_qa_override": bool(sched.get("allow_qa_override")),
            "lang": sched.get("language") or None,
        }
        params["auto_sync_multichannel"] = bool(sched.get("distribution"))
        return self.enqueue(
            kind="stage",
            project_slug=sched["project_slug"],
            stage="publish",
            params=params,
        )

    def enqueue(
        self,
        kind: str,
        project_slug: str | None = None,
        stage: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        job = self.db.create_job(kind=kind, project_slug=project_slug, stage=stage, params=params)
        self._emit(job, f"Queued {kind}" + (f" ({stage})" if stage else ""))
        self._start_worker(job["id"])
        return job

    def enqueue_survival(self, slug, params, auto, *, resume=False):
        kind = "full_auto" if auto else "project_generate"
        with self._lock:
            previous = self.db.list_jobs(project_slug=slug, limit=1)
            if previous and previous[0]["params"] == params and previous[0]["kind"] == kind:
                if not resume or self.db.has_active_jobs_for_project(slug):
                    return previous[0]
            if self.db.has_active_jobs_for_project(slug) or (not resume and (self.paths.projects_dir / slug).exists()):
                raise ValueError("Tên dự án đã có. Chọn tên khác hoặc tiếp tục dự án cũ.")
            job = self.db.create_job(kind=kind, project_slug=slug, stage="full_auto" if auto else "generate", params=params)
        self._emit(job, "Đã xếp hàng phim dài.")
        self._start_worker(job["id"])
        return job

    def cancel(self, job_id: str) -> dict[str, Any] | None:
        job = self.db.get_job(job_id)
        if not job:
            return None
        if job["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
            return job
        with self._lock:
            self._cancelled_ids.add(job_id)
            proc = self._active_procs.pop(job_id, None)
        if proc is not None:
            terminate_process_tree(proc.pid, proc)
        elif job.get("pid"):
            terminate_process_tree(job["pid"], None)
        updated = self.db.update_job(
            job_id,
            status="CANCELLED",
            pid=None,
            error="Cancelled by user",
            finished_at=utc_now(),
        )
        if updated:
            self._mark_stuck_schedule_failed(job, "Đã hủy tải lên. Kiểm tra YouTube Studio trước khi thử lại.")
            self.db.append_log(job_id, "[studio] Job cancelled by user.")
            self._emit(updated, "[studio] Job cancelled by user.")
        return updated

    def resume(self, job_id: str) -> dict[str, Any] | None:
        old = self.db.get_job(job_id)
        if not old:
            return None
        if old.get('params', {}).get('survival') or old.get('params', {}).get('survival_resume'):
            return self.enqueue_survival(old['project_slug'], old['params'], old['kind'] == 'full_auto', resume=True)
        if self._is_upload_job(old) and not old["recoverable"]:
            raise ScheduleConflict("Kiểm tra YouTube Studio trước khi thử lại.")
        return self.enqueue(
            kind=old["kind"],
            project_slug=old.get("project_slug"),
            stage=old.get("stage"),
            params=old.get("params") or {},
        )

    def _utf8_env(self, params: dict[str, Any] | None = None) -> dict[str, str]:
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
        if params:
            # Keep long scripts out of the Windows command line and process listings.
            env["STUDIO_LOCKED_SCENES"] = json.dumps(params.get("locked_scenes"))
            if params.get('survival'):
                env['STUDIO_SURVIVAL_IDEA'] = params['idea']
                if params.get("voice_profile"):
                    env["STUDIO_VOICE_PROFILE"] = json.dumps(params["voice_profile"])
                env['HF_HUB_OFFLINE'] = '1'
            if params.get("max_project_cost") is not None:
                env["STUDIO_MAX_PROJECT_COST"] = str(params["max_project_cost"])
        return env

    def _is_render_job(self, job: dict[str, Any]) -> bool:
        return job.get("stage") in {"render", "full_auto", "threads_render"} or job.get("kind") in {"render", "batch_render", "full_auto"}

    def _is_upload_job(self, job: dict[str, Any]) -> bool:
        return job.get("stage") == "publish" or job.get("kind") == "publish"

    def _default_build_command(self, job: dict[str, Any]) -> list[str]:
        main_py = str(self.paths.root / "main.py")
        kind = job["kind"]
        params = job.get("params") or {}
        if kind == "style_analyze":
            raise ValueError("Phân tích style từ video mẫu đã được tắt để cố định thương hiệu Người Que và tránh tốn token AI.")
        if params.get("survival"):
            cmd = [sys.executable, main_py, "--survival", "--slug", job["project_slug"],
                   "--duration", str(params["duration"])]
            if kind == "full_auto":
                cmd.append("--auto")
            return cmd
        if kind == "full_auto":
            cmd = [
                sys.executable,
                main_py,
                "--full-auto",
                "--slug",
                str(params.get("slug") or job.get("project_slug") or ""),
                "--duration",
                str(params.get("duration", 45)),
                "--motion-mode",
                str(params.get("motion_mode") or "hybrid"),
                "--provider",
                str(params.get("image_provider") or params.get("provider") or "auto"),
                "--subtitle",
                str(params.get("subtitle_renderer") or "ass"),
            ]
            if params.get("pause_before_render"):
                cmd.append("--pause-before-render")
            if params.get("idea"):
                cmd += ["--idea", str(params["idea"])]
            if params.get("style"):
                cmd += ["--style", str(params["style"])]
        elif kind == "project_generate":
            cmd = [
                sys.executable,
                main_py,
                "--create-project",
                "--idea",
                str(params["idea"]),
                "--style",
                str(params["style"]),
                "--slug",
                str(params["slug"]),
                "--lang",
                "vi",
                "--duration",
                str(params.get("duration", 45)),
                "--motion-mode",
                str(params.get("motion_mode") or "hybrid"),
            ]
        if kind in {"full_auto", "project_generate"}:
            if params.get("render_mode"):
                cmd += ["--render-mode", params["render_mode"]]
            if params.get("preserve_script"):
                cmd.append("--preserve-script")
            if params.get("director_skill"):
                cmd += ["--director-skill", params["director_skill"]]
            if params.get("director_mix"):
                cmd.append("--director-mix")
            return cmd
        if kind == "plan_7d":
            raise ValueError("Chức năng lập kế hoạch 7 ngày AI đã được gỡ bỏ để tiết kiệm token.")
        if kind == "trend_scan":
            raise ValueError("Chức năng Radar xu hướng đã được gỡ bỏ để tiết kiệm token.")
        if kind == "stage":
            slug = str(job["project_slug"])
            stage = str(job["stage"])
            proj_json = str(self.paths.projects_dir / slug / "project.json")
            cmd = [sys.executable, main_py, proj_json, "--stage", stage]
            if params.get("provider"):
                cmd += ["--provider", str(params["provider"])]
            if params.get("scene_id"):
                cmd += ["--scene", str(params["scene_id"])]
            if params.get("force"):
                cmd.append("--force")
            if stage == "render" and params.get("subtitle_renderer"):
                cmd += ["--subtitle", str(params["subtitle_renderer"])]
            if stage in {"render", "qa", "seo", "publish"} and params.get("lang"):
                cmd += ["--lang", str(params["lang"])]
            if stage == "localize":
                if params.get("source_lang"):
                    cmd += ["--source-lang", str(params["source_lang"])]
                if params.get("target_lang"):
                    cmd += ["--target-lang", str(params["target_lang"])]
            if stage == "threads_render":
                return [
                    sys.executable,
                    str(self.paths.root / "engine" / "threads_renderer.py"),
                    str(proj_json),
                    "--lang",
                    str(params.get("lang") or "vi"),
                ]
            if stage == "publish":
                if params.get("channel_id"):
                    cmd += ["--channel", str(params["channel_id"])]
                if params.get("mode"):
                    cmd += ["--mode", str(params["mode"])]
                if params.get("schedule_id"):
                    cmd += ["--schedule-id", str(params["schedule_id"]), "--publish-job-id", job["id"]]
                if params.get("allow_qa_override"):
                    cmd.append("--allow-qa-override")
            return cmd
        raise ValueError(f"Unsupported job kind: {kind}")

    def _post_success_hook(self, job: dict[str, Any]) -> None:
        """Apply optional pipeline defaults after project_generate, or trigger multi-channel sync after YouTube publish."""
        params = job.get("params") or {}
        if job.get("stage") == "publish":
            from api.routes.multichannel import dispatch_schedule

            sid = params.get("schedule_id")
            schedule = self.db.get_schedule(sid) if sid else None
            if schedule:
                dispatch_schedule(self.db, self.paths, schedule)
            return

        if job.get("stage") == "render" and job.get("project_slug"):
            path = self.paths.projects_dir / job["project_slug"] / "project.json"
            if path.is_file():
                project = json.loads(path.read_text(encoding="utf-8-sig"))
                if project.get("pipeline", {}).get("stage3d"):
                    from stage3d import usage
                    with self.db._connect() as conn:
                        conn.execute("DELETE FROM stage_usage WHERE project=?", (job["project_slug"],))
                        conn.executemany("INSERT INTO stage_usage(asset,project,version) VALUES (?,?,?)",
                                         [(key,job["project_slug"],"1") for key in usage(project)])
                        conn.commit()
            return
        if job["kind"] != "project_generate" or job.get('params', {}).get('survival'):
            return
        slug = params.get("slug") or job.get("project_slug")
        if not slug:
            return
        proj_path = self.paths.projects_dir / str(slug) / "project.json"
        if not proj_path.is_file():
            return
        from localization import ensure_localizations
        from phase2_common import atomic_json

        data = json.loads(proj_path.read_text(encoding="utf-8-sig"))
        pipeline = data.setdefault("pipeline", {})
        if params.get("image_provider"):
            pipeline.setdefault("image", {})["provider"] = params["image_provider"]
        if "max_project_cost" in params and params["max_project_cost"] is not None:
            pipeline.setdefault("budget", {})["max_project_cost"] = float(params["max_project_cost"])
        if params.get("bilingual") or len(params.get("languages") or []) >= 2:
            ensure_localizations(data)
        else:
            ensure_localizations(data)
        atomic_json(proj_path, data)

    def _mark_stuck_schedule_failed(self, job: dict[str, Any], error: str) -> None:
        if job.get("stage") != "publish":
            return
        sid = (job.get("params") or {}).get("schedule_id")
        if not sid:
            return
        sched = self.db.get_schedule(str(sid))
        if sched and sched.get("status") == "UPLOADING":
            self.db.update_schedule(str(sid), expected_status="UPLOADING", status="FAILED", error=error)

    def _run_batch_job(self, job_id: str, job: dict[str, Any]) -> None:
        """Run sequential batch_images or batch_render with partial success and 402/429 halt."""
        params = job.get("params") or {}
        slugs: list[str] = [str(s) for s in (params.get("slugs") or [])]
        is_images = job["kind"] == "batch_images"
        stage = "image" if is_images else "render"
        running = self.db.update_job(job_id, status="RUNNING", progress_pct=5, started_at=utc_now())
        if running:
            self._emit(running, f"[batch] Starting {job['kind']} for {len(slugs)} project(s)")

        succeeded = 0
        failed = 0
        consecutive_rate_limit = 0
        halted_reason: str | None = None

        for idx, slug in enumerate(slugs, 1):
            with self._lock:
                if job_id in self._cancelled_ids or self._shutdown:
                    self._cancelled_ids.discard(job_id)
                    return

            sub_stage = stage
            if not is_images:
                source = self.paths.projects_dir / slug / "project.json"
                if source.is_file() and json.loads(source.read_text(encoding="utf-8-sig")).get("engine") == "threads_gameplay":
                    sub_stage = "threads_render"
            sub_job = {
                "id": job_id,
                "kind": "stage",
                "project_slug": slug,
                "stage": sub_stage,
                "params": {
                    "provider": params.get("provider"),
                    "force": bool(params.get("force")),
                    "lang": params.get("lang") or ("vi" if not is_images else None),
                    "subtitle_renderer": params.get("subtitle_renderer") or "ass",
                },
            }
            cmd = self._command_builder(sub_job)
            kwargs: dict[str, Any] = {
                "cwd": str(self.paths.root),
                "env": {**self._utf8_env(), "STUDIO_DB_PATH": str(self.paths.db_path),
                        "STUDIO_PROJECT_SLUG": sub_job.get("project_slug") or ""},
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
            }
            if os.name == "nt":
                kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
            else:
                kwargs["start_new_session"] = True

            proc = subprocess.Popen(cmd, **kwargs)
            with self._lock:
                self._active_procs[job_id] = proc
            out_text, _ = proc.communicate()
            rc = proc.returncode
            with self._lock:
                self._active_procs.pop(job_id, None)

            if out_text:
                for line in out_text.splitlines()[-15:]:
                    self.db.append_log(job_id, f"[{slug}] {line}")

            pct = min(98, int(round(idx * 100 / max(1, len(slugs)))))
            if rc == 0:
                succeeded += 1
                consecutive_rate_limit = 0
                cur = self.db.update_job(job_id, progress_pct=pct)
                if cur:
                    self._emit(cur, f"[batch] {slug}: OK ({idx}/{len(slugs)})")
            else:
                failed += 1
                tr = translate_error(f"exit {rc}", out_text or "")
                cur = self.db.update_job(job_id, progress_pct=pct)
                if cur:
                    self._emit(cur, f"[batch] {slug}: FAILED ({tr['error_code']})")
                if tr["error_code"] in {"IMAGE_PROVIDER_PAYMENT_REQUIRED", "IMAGE_PROVIDER_RATE_LIMIT"}:
                    consecutive_rate_limit += 1
                    if consecutive_rate_limit >= 2:
                        halted_reason = f"Halted early after repeated {tr['error_code']} ({succeeded} ok, {failed} failed)"
                        self.db.append_log(job_id, f"[batch] {halted_reason}")
                        break
                else:
                    consecutive_rate_limit = 0

        if halted_reason or (failed > 0 and succeeded == 0):
            latest_logs = (self.db.get_job(job_id) or {}).get("logs") or ""
            err_msg = halted_reason or f"Batch failed ({succeeded} ok, {failed} failed)"
            tr = translate_error(err_msg, latest_logs)
            done = self.db.update_job(
                job_id,
                status="FAILED",
                pid=None,
                error=err_msg,
                error_code=tr["error_code"],
                user_message_vi=tr["user_message_vi"],
                suggested_action=tr["suggested_action"],
                recoverable=tr["recoverable"],
                finished_at=utc_now(),
            )
            if done:
                self._emit(done, f"[batch] {err_msg}")
        else:
            summary = f"[batch] Completed: {succeeded} succeeded, {failed} failed"
            done = self.db.update_job(
                job_id,
                status="COMPLETED",
                progress_pct=100,
                pid=None,
                finished_at=utc_now(),
            )
            if done:
                self.db.append_log(job_id, summary)
                self._emit(done, summary)

    def _get_project_lock(self, slug: str | None) -> threading.Lock | None:
        clean = str(slug or "").strip()
        if not clean:
            return None
        with self._lock:
            lock = self._project_locks.get(clean)
            if lock is None:
                lock = threading.Lock()
                self._project_locks[clean] = lock
            return lock

    def _run_worker(self, job_id: str) -> None:
        job = self.db.get_job(job_id)
        if not job:
            return
        proj_slug = job.get("project_slug") or (job.get("params") or {}).get("slug")
        proj_lock = self._get_project_lock(str(proj_slug) if proj_slug else None)
        sem = (
            self._render_sem
            if self._is_render_job(job)
            else self._upload_sem
            if self._is_upload_job(job)
            else self._general_sem
        )
        if proj_lock is not None:
            proj_lock.acquire()
        sem.acquire()
        proc: subprocess.Popen | None = None
        try:
            with self._lock:
                if job_id in self._cancelled_ids or self._shutdown:
                    self._cancelled_ids.discard(job_id)
                    return

            if self._is_upload_job(job):
                self.db.update_job(job_id, status="RUNNING", started_at=utc_now())
            if job["kind"] in {"batch_images", "batch_render"}:
                self._run_batch_job(job_id, job)
                return

            cmd = self._command_builder(job)
            params = job["params"] if job["kind"] in {"full_auto", "project_generate"} else None
            kwargs: dict[str, Any] = {
                "cwd": str(self.paths.root),
                "env": {**self._utf8_env(params), "STUDIO_DB_PATH": str(self.paths.db_path),
                        "STUDIO_PROJECTS_ROOT": str(self.paths.projects_dir),
                        "STUDIO_PROJECT_SLUG": job.get("project_slug") or ""},
                "stdout": subprocess.PIPE,
                "stderr": subprocess.STDOUT,
                "text": True,
                "encoding": "utf-8",
                "errors": "replace",
                "bufsize": 1,
            }
            if os.name == "nt":
                kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
            else:
                kwargs["start_new_session"] = True

            proc = subprocess.Popen(cmd, **kwargs)
            with self._lock:
                if job_id in self._cancelled_ids or self._shutdown:
                    self._cancelled_ids.discard(job_id)
                    terminate_process_tree(proc.pid, proc)
                    return
                self._active_procs[job_id] = proc

            running = self.db.update_job(
                job_id,
                status="RUNNING",
                pid=proc.pid,
                progress_pct=10,
                started_at=utc_now(),
            )
            if running:
                self._emit(running, f"[studio] Started PID {proc.pid}")

            line_count = 0
            last_pct = 10
            is_survival = bool((params or {}).get('survival') or (params or {}).get('survival_resume'))
            has_explicit_progress = False
            assert proc.stdout is not None
            for raw_line in proc.stdout:
                line = raw_line.rstrip("\r\n")
                if not line:
                    continue
                line_count += 1
                self.db.append_log(job_id, line)
                if line.startswith("[PROGRESS]"):
                    token = line.split()[1].rstrip("%") if len(line.split()) > 1 else ""
                    if token.isdigit():
                        has_explicit_progress = True
                        last_pct = max(last_pct if is_survival else 0, min(99, int(token)))
                elif not has_explicit_progress:
                    last_pct = min(95, 10 + line_count * 5)
                current = self.db.update_job(job_id, progress_pct=last_pct)
                if current:
                    self._emit(current, line)

            rc = proc.wait()
            with self._lock:
                self._active_procs.pop(job_id, None)
                was_cancelled = job_id in self._cancelled_ids
                self._cancelled_ids.discard(job_id)

            if was_cancelled or self._shutdown:
                return

            if rc == 0:
                self._post_success_hook(job)
                done = self.db.update_job(
                    job_id,
                    status="COMPLETED",
                    progress_pct=100,
                    pid=None,
                    finished_at=utc_now(),
                )
                if done:
                    self._emit(done, "[studio] Completed successfully.")
            else:
                latest_logs = (self.db.get_job(job_id) or {}).get("logs") or ""
                lines = [ln.strip() for ln in latest_logs.splitlines() if ln.strip()]
                detail = next(
                    (ln for ln in reversed(lines) if ln.startswith(("ERROR:", "RuntimeError:", "ValueError:", "FileNotFoundError:")) or "Error:" in ln),
                    lines[-1] if lines else "",
                )
                if is_survival and 'Đã tạm dừng ở ranh giới cảnh' in detail:
                    paused = self.db.update_job(job_id, status='INTERRUPTED', pid=None, error=detail, finished_at=utc_now())
                    if paused:
                        self._emit(paused, detail)
                    return
                err_msg = f"exit {rc}: {detail[:240]}" if detail else f"Process exited with code {rc}"
                self._mark_stuck_schedule_failed(job, err_msg)
                tr = translate_error(err_msg, latest_logs)
                failed = self.db.update_job(
                    job_id,
                    status="FAILED",
                    pid=None,
                    error=err_msg,
                    error_code=tr["error_code"],
                    user_message_vi=tr["user_message_vi"],
                    suggested_action=tr["suggested_action"],
                    recoverable=tr["recoverable"],
                    finished_at=utc_now(),
                )
                if failed:
                    self._emit(failed, f"[studio] Failed with exit code {rc}")
        except Exception as exc:
            with self._lock:
                self._active_procs.pop(job_id, None)
                was_cancelled = job_id in self._cancelled_ids
                self._cancelled_ids.discard(job_id)
            if not was_cancelled and not self._shutdown:
                self._mark_stuck_schedule_failed(job, str(exc))
                latest_logs = (self.db.get_job(job_id) or {}).get("logs") or ""
                tr = translate_error(str(exc), latest_logs)
                failed = self.db.update_job(
                    job_id,
                    status="FAILED",
                    pid=None,
                    error=str(exc),
                    error_code=tr["error_code"],
                    user_message_vi=tr["user_message_vi"],
                    suggested_action=tr["suggested_action"],
                    recoverable=tr["recoverable"],
                    finished_at=utc_now(),
                )
                if failed:
                    self.db.append_log(job_id, f"[studio] Error: {exc}")
                    self._emit(failed, f"[studio] Error: {exc}")
        finally:
            if proc is not None:
                if proc.poll() is None:
                    terminate_process_tree(proc.pid, proc)
                if proc.stdout is not None:
                    try:
                        proc.stdout.close()
                    except OSError:
                        pass
            sem.release()
            if proj_lock is not None:
                proj_lock.release()


async def sse_event_generator(manager: JobManager, request: Any):
    """Async generator for FastAPI StreamingResponse (SSE)."""
    q = manager.subscribe()
    try:
        yield "event: connected\ndata: {}\n\n"
        while True:
            if await request.is_disconnected():
                break
            try:
                event = await asyncio.to_thread(q.get, True, 1.0)
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            except queue.Empty:
                yield ": keepalive\n\n"
    finally:
        manager.unsubscribe(q)
