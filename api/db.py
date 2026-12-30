"""SQLite WAL job store for Local Web Studio."""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ScheduleConflict(ValueError):
    pass


class JobDB:
    def __init__(self, db_path: Path):
        self.db_path = Path(db_path)
        self._lock = threading.Lock()
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self.db_path), timeout=10, check_same_thread=False)
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA busy_timeout=10000;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            yield conn
        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS jobs (
                    id TEXT PRIMARY KEY,
                    kind TEXT NOT NULL,
                    project_slug TEXT,
                    stage TEXT,
                    params_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    progress_pct INTEGER NOT NULL DEFAULT 0,
                    pid INTEGER,
                    error TEXT,
                    error_code TEXT NOT NULL DEFAULT '',
                    user_message_vi TEXT NOT NULL DEFAULT '',
                    suggested_action TEXT NOT NULL DEFAULT '',
                    recoverable INTEGER NOT NULL DEFAULT 1,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    director_skill TEXT NOT NULL DEFAULT '',
                    hook_type TEXT NOT NULL DEFAULT '',
                    logs TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    finished_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS youtube_channels (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    avatar_url TEXT NOT NULL DEFAULT '',
                    default_language TEXT NOT NULL DEFAULT '',
                    default_description_footer TEXT NOT NULL DEFAULT '',
                    default_tags_json TEXT NOT NULL DEFAULT '[]',
                    default_category_id TEXT NOT NULL DEFAULT '22',
                    encrypted_token TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    is_verified_audit INTEGER NOT NULL DEFAULT 0,
                    quota_date_pt TEXT NOT NULL DEFAULT '',
                    quota_used INTEGER NOT NULL DEFAULT 0,
                    uploads_used_today INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS retention_reports (
                    video_id TEXT PRIMARY KEY,
                    snapshot_json TEXT NOT NULL,
                    report_json TEXT,
                    imported_at TEXT
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS publish_schedules (
                    id TEXT PRIMARY KEY,
                    project_slug TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    language TEXT NOT NULL DEFAULT '',
                    title TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    tags_json TEXT NOT NULL DEFAULT '[]',
                    mode TEXT NOT NULL DEFAULT 'private_draft',
                    scheduled_at TEXT,
                    status TEXT NOT NULL DEFAULT 'QUEUED',
                    youtube_video_id TEXT,
                    youtube_privacy_status TEXT NOT NULL DEFAULT '',
                    last_synced_at TEXT NOT NULL DEFAULT '',
                    duplicate_of_schedule_id TEXT NOT NULL DEFAULT '',
                    idempotency_key TEXT UNIQUE,
                    allow_qa_override INTEGER NOT NULL DEFAULT 0,
                    error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS video_metrics (
                    id TEXT PRIMARY KEY,
                    channel_id TEXT NOT NULL,
                    project_slug TEXT NOT NULL,
                    youtube_video_id TEXT NOT NULL UNIQUE,
                    style_ref TEXT NOT NULL DEFAULT 'unknown',
                    hook_text TEXT NOT NULL DEFAULT '',
                    published_at_utc TEXT NOT NULL DEFAULT '',
                    publish_hour_local INTEGER NOT NULL DEFAULT 0,
                    views INTEGER NOT NULL DEFAULT 0,
                    avg_view_duration_sec REAL NOT NULL DEFAULT 0,
                    avg_view_percentage REAL NOT NULL DEFAULT 0,
                    likes INTEGER NOT NULL DEFAULT 0,
                    comments INTEGER NOT NULL DEFAULT 0,
                    shares INTEGER NOT NULL DEFAULT 0,
                    subscribers_gained INTEGER NOT NULL DEFAULT 0,
                    engagement_rate REAL NOT NULL DEFAULT 0,
                    performance_score REAL NOT NULL DEFAULT 0,
                    is_mature INTEGER NOT NULL DEFAULT 0,
                    synced_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS content_plans (
                    id TEXT PRIMARY KEY,
                    channel_id TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    insights_json TEXT NOT NULL DEFAULT '[]',
                    status TEXT NOT NULL DEFAULT 'ACTIVE',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS content_plan_items (
                    id TEXT PRIMARY KEY,
                    plan_id TEXT NOT NULL,
                    channel_id TEXT NOT NULL,
                    scheduled_at_utc TEXT NOT NULL,
                    slug TEXT NOT NULL,
                    style_ref TEXT NOT NULL,
                    idea TEXT NOT NULL,
                    hook_angle TEXT NOT NULL DEFAULT '',
                    target_duration_sec INTEGER NOT NULL DEFAULT 40,
                    rationale TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'PROPOSED',
                    project_slug TEXT,
                    schedule_id TEXT,
                    last_error TEXT,
                    updated_at TEXT NOT NULL DEFAULT ''
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS channel_autopilot_configs (
                    channel_id TEXT PRIMARY KEY,
                    enabled INTEGER NOT NULL DEFAULT 0,
                    mode TEXT NOT NULL DEFAULT 'semi_auto',
                    videos_per_day INTEGER NOT NULL DEFAULT 1,
                    max_project_cost_usd REAL NOT NULL DEFAULT 0.0,
                    default_language TEXT NOT NULL DEFAULT 'vi',
                    default_image_provider TEXT NOT NULL DEFAULT 'manual',
                    consecutive_failures INTEGER NOT NULL DEFAULT 0,
                    paused_reason TEXT,
                    last_analytics_sync_at TEXT
                )
                """
            )
            # Safe idempotent migrations for existing SQLite databases
            ch_cols = {r["name"] for r in conn.execute("PRAGMA table_info(youtube_channels)").fetchall()}
            if "avatar_url" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN avatar_url TEXT NOT NULL DEFAULT ''")
            if "default_language" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN default_language TEXT NOT NULL DEFAULT ''")
            if "default_description_footer" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN default_description_footer TEXT NOT NULL DEFAULT ''")
            if "default_tags_json" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN default_tags_json TEXT NOT NULL DEFAULT '[]'")
            if "default_category_id" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN default_category_id TEXT NOT NULL DEFAULT '22'")
            if "uploads_used_today" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN uploads_used_today INTEGER NOT NULL DEFAULT 0")
            if "subscriber_count" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN subscriber_count INTEGER NOT NULL DEFAULT 0")
            if "total_view_count" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN total_view_count INTEGER NOT NULL DEFAULT 0")
            if "video_count" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN video_count INTEGER NOT NULL DEFAULT 0")
            if "stats_synced_at" not in ch_cols:
                conn.execute("ALTER TABLE youtube_channels ADD COLUMN stats_synced_at TEXT NOT NULL DEFAULT ''")
            vm_cols = {r["name"] for r in conn.execute("PRAGMA table_info(video_metrics)").fetchall()}
            if "title" not in vm_cols:
                conn.execute("ALTER TABLE video_metrics ADD COLUMN title TEXT NOT NULL DEFAULT ''")
            if "thumbnail_url" not in vm_cols:
                conn.execute("ALTER TABLE video_metrics ADD COLUMN thumbnail_url TEXT NOT NULL DEFAULT ''")
            if "subscribers_lost" not in vm_cols:
                conn.execute("ALTER TABLE video_metrics ADD COLUMN subscribers_lost INTEGER NOT NULL DEFAULT 0")
            if "privacy_status" not in vm_cols:
                conn.execute("ALTER TABLE video_metrics ADD COLUMN privacy_status TEXT NOT NULL DEFAULT 'public'")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS channel_daily_metrics (
                    channel_id TEXT NOT NULL,
                    metric_date TEXT NOT NULL,
                    views INTEGER NOT NULL DEFAULT 0,
                    subscribers_gained INTEGER NOT NULL DEFAULT 0,
                    subscribers_lost INTEGER NOT NULL DEFAULT 0,
                    estimated_minutes_watched REAL NOT NULL DEFAULT 0,
                    shares INTEGER NOT NULL DEFAULT 0,
                    synced_at TEXT NOT NULL,
                    PRIMARY KEY (channel_id, metric_date)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS video_metric_snapshots (
                    youtube_video_id TEXT NOT NULL,
                    snapshot_date TEXT NOT NULL,
                    views INTEGER NOT NULL DEFAULT 0,
                    likes INTEGER NOT NULL DEFAULT 0,
                    comments INTEGER NOT NULL DEFAULT 0,
                    synced_at TEXT NOT NULL,
                    PRIMARY KEY (youtube_video_id, snapshot_date)
                )
                """
            )
            ps_cols = {r["name"] for r in conn.execute("PRAGMA table_info(publish_schedules)").fetchall()}
            for column in ("youtube_upload_status", "youtube_publish_at", "youtube_status_reason"):
                if column not in ps_cols:
                    conn.execute(f"ALTER TABLE publish_schedules ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")
            if "distribution_json" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN distribution_json TEXT NOT NULL DEFAULT '{}'")
            if "approved_video_sha256" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN approved_video_sha256 TEXT")
            if "language" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN language TEXT NOT NULL DEFAULT ''")
            if "youtube_privacy_status" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN youtube_privacy_status TEXT NOT NULL DEFAULT ''")
            if "last_synced_at" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN last_synced_at TEXT NOT NULL DEFAULT ''")
            if "duplicate_of_schedule_id" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN duplicate_of_schedule_id TEXT NOT NULL DEFAULT ''")
            if "first_comment_text" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN first_comment_text TEXT NOT NULL DEFAULT ''")
            if "first_comment_id" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN first_comment_id TEXT NOT NULL DEFAULT ''")
            if "first_comment_posted_at" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN first_comment_posted_at TEXT NOT NULL DEFAULT ''")
            if "comment_status" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN comment_status TEXT NOT NULL DEFAULT 'NONE'")
            if "comment_id" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN comment_id TEXT NOT NULL DEFAULT ''")
            if "comment_error" not in ps_cols:
                conn.execute("ALTER TABLE publish_schedules ADD COLUMN comment_error TEXT NOT NULL DEFAULT ''")

            job_cols = {r["name"] for r in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "error_code" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN error_code TEXT NOT NULL DEFAULT ''")
            if "user_message_vi" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN user_message_vi TEXT NOT NULL DEFAULT ''")
            if "suggested_action" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN suggested_action TEXT NOT NULL DEFAULT ''")
            if "recoverable" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN recoverable INTEGER NOT NULL DEFAULT 1")
            if "retry_count" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN retry_count INTEGER NOT NULL DEFAULT 0")
            if "director_skill" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN director_skill TEXT NOT NULL DEFAULT ''")
            if "hook_type" not in job_cols:
                conn.execute("ALTER TABLE jobs ADD COLUMN hook_type TEXT NOT NULL DEFAULT ''")

            # --- Radar Xu hướng tables (Stage 1 -> 3) ---
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trend_sources (
                    id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    name TEXT NOT NULL,
                    identifier TEXT NOT NULL,
                    resolved_channel_id TEXT NOT NULL DEFAULT '',
                    uploads_playlist_id TEXT NOT NULL DEFAULT '',
                    language TEXT NOT NULL DEFAULT 'en',
                    group_tag TEXT NOT NULL DEFAULT '',
                    notes TEXT NOT NULL DEFAULT '',
                    enabled INTEGER NOT NULL DEFAULT 0,
                    is_preset INTEGER NOT NULL DEFAULT 0,
                    last_fetched_at TEXT NOT NULL DEFAULT '',
                    last_status TEXT NOT NULL DEFAULT '',
                    last_error TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    UNIQUE(source_type, identifier)
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trend_items (
                    id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL,
                    source_type TEXT NOT NULL,
                    external_id TEXT NOT NULL UNIQUE,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '',
                    summary_raw TEXT NOT NULL DEFAULT '',
                    author TEXT NOT NULL DEFAULT '',
                    language TEXT NOT NULL DEFAULT 'en',
                    published_at TEXT NOT NULL DEFAULT '',
                    duration_s INTEGER NOT NULL DEFAULT 0,
                    is_short_candidate INTEGER NOT NULL DEFAULT 0,
                    views INTEGER NOT NULL DEFAULT 0,
                    likes INTEGER NOT NULL DEFAULT 0,
                    comments INTEGER NOT NULL DEFAULT 0,
                    top_comments_json TEXT NOT NULL DEFAULT '[]',
                    velocity_score REAL NOT NULL DEFAULT 0,
                    engagement_rate REAL NOT NULL DEFAULT 0,
                    rank_score REAL NOT NULL DEFAULT 0,
                    cluster_id TEXT NOT NULL DEFAULT '',
                    fetched_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trend_items_expires ON trend_items(expires_at)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trend_items_rank ON trend_items(rank_score DESC)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trend_items_source ON trend_items(source_id)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trend_briefs (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL,
                    topic_title TEXT NOT NULL,
                    angle_vi TEXT NOT NULL DEFAULT '',
                    hook_pattern TEXT NOT NULL DEFAULT '',
                    audience_questions_json TEXT NOT NULL DEFAULT '[]',
                    key_facts_json TEXT NOT NULL DEFAULT '[]',
                    source_item_ids_json TEXT NOT NULL DEFAULT '[]',
                    source_links_json TEXT NOT NULL DEFAULT '[]',
                    niche_tag TEXT NOT NULL DEFAULT 'tech_ai',
                    trend_score REAL NOT NULL DEFAULT 0,
                    is_duplicate_of_project INTEGER NOT NULL DEFAULT 0,
                    duplicate_project_slug TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'new',
                    used_project_slug TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trend_briefs_status ON trend_briefs(status)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_trend_briefs_created ON trend_briefs(created_at DESC)")

            ti_cols = {r["name"] for r in conn.execute("PRAGMA table_info(trend_items)").fetchall()}
            if "score_breakdown_json" not in ti_cols:
                conn.execute("ALTER TABLE trend_items ADD COLUMN score_breakdown_json TEXT NOT NULL DEFAULT '{}'")
            tb_cols = {r["name"] for r in conn.execute("PRAGMA table_info(trend_briefs)").fetchall()}
            if "score_breakdown_json" not in tb_cols:
                conn.execute("ALTER TABLE trend_briefs ADD COLUMN score_breakdown_json TEXT NOT NULL DEFAULT '{}'")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS trend_quota_daily (
                    quota_date_pt TEXT PRIMARY KEY,
                    search_calls_used INTEGER NOT NULL DEFAULT 0,
                    read_units_used INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS channel_goals (
                    channel_id TEXT PRIMARY KEY,
                    target_videos_per_week INTEGER NOT NULL DEFAULT 7,
                    primary_styles_json TEXT NOT NULL DEFAULT '[]',
                    subscriber_goal INTEGER NOT NULL DEFAULT 1000,
                    views_90d_goal INTEGER NOT NULL DEFAULT 10000000,
                    notes TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                )
                """
            )
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS library_assets (
                    id TEXT PRIMARY KEY, sha256 TEXT NOT NULL, name TEXT NOT NULL,
                    location TEXT NOT NULL, view TEXT NOT NULL, tags TEXT NOT NULL,
                    width INTEGER NOT NULL, height INTEGER NOT NULL, state TEXT NOT NULL,
                    source TEXT NOT NULL, created_at TEXT NOT NULL,
                    UNIQUE(sha256, location, view)
                );
                CREATE INDEX IF NOT EXISTS library_search ON library_assets(state,location,view);
                CREATE TABLE IF NOT EXISTS stage_usage (
                    asset TEXT NOT NULL, project TEXT NOT NULL, version TEXT NOT NULL,
                    PRIMARY KEY(asset,project)
                );
                CREATE TABLE IF NOT EXISTS library_usage (
                    project TEXT NOT NULL, scene TEXT NOT NULL, shot TEXT NOT NULL,
                    asset TEXT NOT NULL, applied_at TEXT NOT NULL,
                    PRIMARY KEY(project,scene,shot)
                );
                CREATE INDEX IF NOT EXISTS library_by_asset ON library_usage(asset);
            """)
            conn.commit()
        self.migrate_duplicate_schedules()

    def migrate_duplicate_schedules(self) -> int:
        """One-time safe normalization: mark legacy duplicate UPLOADED rows as SKIPPED_DUPLICATE."""
        migrated = 0
        with self._lock, self._connect() as conn:
            dups = conn.execute(
                """
                SELECT id, youtube_video_id FROM publish_schedules
                WHERE status = 'UPLOADED'
                  AND (idempotency_key IS NULL OR idempotency_key = '')
                  AND (error LIKE '%bỏ qua upload trùng%' OR error LIKE '%đã được đăng trước đó%')
                """
            ).fetchall()
            for row in dups:
                orig_id = ""
                if row["youtube_video_id"]:
                    orig = conn.execute(
                        """
                        SELECT id FROM publish_schedules
                        WHERE youtube_video_id = ?
                          AND id != ?
                          AND idempotency_key IS NOT NULL
                          AND idempotency_key != ''
                        ORDER BY created_at ASC
                        LIMIT 1
                        """,
                        (row["youtube_video_id"], row["id"]),
                    ).fetchone()
                    if orig:
                        orig_id = str(orig["id"])
                conn.execute(
                    """
                    UPDATE publish_schedules
                    SET status = 'SKIPPED_DUPLICATE',
                        duplicate_of_schedule_id = ?,
                        updated_at = ?
                    WHERE id = ?
                    """,
                    (orig_id, utc_now(), row["id"]),
                )
                migrated += 1
            conn.commit()
        return migrated

    def mark_interrupted(self) -> int:
        now = utc_now()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                UPDATE jobs
                SET status = 'INTERRUPTED',
                    pid = NULL,
                    error = COALESCE(error, 'Server restarted while job was running'),
                    finished_at = ?
                WHERE status = 'RUNNING'
                """,
                (now,),
            )
            conn.commit()
            return cur.rowcount

    def recover_stale_jobs(self, max_retries: int = 2) -> dict[str, list[str]]:
        """Re-queue stale RUNNING/INTERRUPTED jobs under retry budget; mark exhausted ones INTERRUPTED."""
        now = utc_now()
        requeued: list[str] = []
        exhausted: list[str] = []
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """SELECT id, status, stage, params_json, COALESCE(retry_count, 0) AS retry_count
                   FROM jobs WHERE status IN ('RUNNING', 'INTERRUPTED')
                   OR (status='QUEUED' AND stage='publish')"""
            ).fetchall()
            for r in rows:
                jid = str(r["id"])
                rc = int(r["retry_count"] or 0)
                if r["stage"] == "publish":
                    sid = json.loads(r["params_json"] or "{}").get("schedule_id")
                    schedule = conn.execute("SELECT * FROM publish_schedules WHERE id=?", (sid,)).fetchone()
                    if schedule and schedule["status"] in ("UPLOADED", "SKIPPED_DUPLICATE"):
                        conn.execute("UPDATE jobs SET status='COMPLETED', progress_pct=100, pid=NULL, finished_at=? WHERE id=?", (now, jid))
                        continue
                    if (r["status"] == "QUEUED" and schedule and schedule["status"] == "UPLOADING"
                            and not schedule["idempotency_key"]):
                        requeued.append(jid)
                        continue
                    message = "Đăng bị gián đoạn. Kiểm tra YouTube Studio trước khi thử lại."
                    conn.execute("""UPDATE jobs SET status='INTERRUPTED', pid=NULL, recoverable=0,
                                    error=?, user_message_vi=?, finished_at=? WHERE id=?""",
                                 (message, message, now, jid))
                    conn.execute("""UPDATE publish_schedules SET status='FAILED', error=?, updated_at=?
                                    WHERE id=? AND status='UPLOADING'""", (message, now, sid))
                    exhausted.append(jid)
                    continue
                if rc < max_retries:
                    conn.execute(
                        """
                        UPDATE jobs
                        SET status = 'QUEUED',
                            pid = NULL,
                            retry_count = ?,
                            error = 'Server khởi động lại — tự động xếp hàng chạy tiếp (Smart Resume).',
                            user_message_vi = 'Tác vụ được tự động khôi phục sau khi máy chủ khởi động lại.',
                            started_at = NULL,
                            finished_at = NULL
                        WHERE id = ?
                        """,
                        (rc + 1, jid),
                    )
                    requeued.append(jid)
                else:
                    conn.execute(
                        """
                        UPDATE jobs
                        SET status = 'INTERRUPTED',
                            pid = NULL,
                            error = COALESCE(NULLIF(error, ''), 'Đã vượt giới hạn tự khôi phục sau khi khởi động lại.'),
                            user_message_vi = 'Tác vụ bị gián đoạn quá 2 lần khởi động lại — vui lòng bấm Thử lại thủ công.',
                            finished_at = ?
                        WHERE id = ?
                        """,
                        (now, jid),
                    )
                    exhausted.append(jid)
            conn.execute("""UPDATE publish_schedules SET status='FAILED', error=?, updated_at=?
                            WHERE status='UPLOADING' AND NOT EXISTS (
                                SELECT 1 FROM jobs WHERE stage='publish' AND status='QUEUED'
                                AND json_extract(params_json, '$.schedule_id')=publish_schedules.id)""",
                         ("Lịch bị gián đoạn. Kiểm tra YouTube Studio trước khi thử lại.", now))
            conn.commit()
        return {"requeued": requeued, "exhausted": exhausted}

    def create_job(
        self,
        kind: str,
        project_slug: str | None = None,
        stage: str | None = None,
        params: dict[str, Any] | None = None,
        director_skill: str = "",
        hook_type: str = "",
    ) -> dict[str, Any]:
        job_id = uuid.uuid4().hex[:12]
        now = utc_now()
        params_json = json.dumps(params or {}, ensure_ascii=False)
        with self._lock, self._connect() as conn:
            if stage == "publish" and (params or {}).get("schedule_id"):
                claimed = conn.execute(
                    """UPDATE publish_schedules SET status='UPLOADING', error=NULL, updated_at=?
                       WHERE id=? AND status IN ('DRAFT','QUEUED','FAILED')
                       AND COALESCE(youtube_video_id,'')='' AND idempotency_key IS NULL
                       AND channel_id=? AND project_slug=?
                       AND NOT EXISTS (SELECT 1 FROM publish_schedules active
                           WHERE active.channel_id = publish_schedules.channel_id
                           AND active.project_slug = publish_schedules.project_slug
                           AND active.id != publish_schedules.id
                           AND (active.status='UPLOADING' OR (active.status='FAILED' AND active.idempotency_key IS NOT NULL)))""",
                    (now, params["schedule_id"], params.get("channel_id"), project_slug),
                )
                if not claimed.rowcount:
                    raise ScheduleConflict("Lịch đang xử lý, đã tải lên hoặc cần đối soát với YouTube.")
            conn.execute(
                """
                INSERT INTO jobs (id, kind, project_slug, stage, params_json, status, progress_pct, director_skill, hook_type, created_at)
                VALUES (?, ?, ?, ?, ?, 'QUEUED', 0, ?, ?, ?)
                """,
                (job_id, kind, project_slug, stage, params_json, director_skill, hook_type, now),
            )
            conn.commit()
        return self.get_job(job_id)  # type: ignore[return-value]

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["recoverable"] = bool(d.get("recoverable", 1))
        try:
            d["params"] = json.loads(d.pop("params_json") or "{}")
        except json.JSONDecodeError:
            d["params"] = {}
        return d

    def get_job(self, job_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            return self._row_to_dict(row)

    def list_jobs(self, limit: int = 50, project_slug: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM jobs"
        clauses: list[str] = []
        args: list[Any] = []
        if project_slug:
            clauses.append("project_slug = ?")
            args.append(project_slug)
        if status:
            clauses.append("status = ?")
            args.append(status)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
            return [self._row_to_dict(r) for r in rows if r is not None]

    def list_recent_director_history(self, limit: int = 2) -> list[dict[str, str]]:
        """Return the last N distinct episodes with recorded director_skill / hook_type."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT project_slug, director_skill, hook_type, created_at
                FROM jobs
                WHERE (director_skill != '' OR hook_type != '')
                  AND project_slug IS NOT NULL AND project_slug != ''
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (max(1, int(limit) * 5),),
            ).fetchall()
        seen: set[str] = set()
        out: list[dict[str, str]] = []
        for r in rows:
            slug = str(r["project_slug"] or "")
            if slug in seen:
                continue
            seen.add(slug)
            out.append(
                {
                    "project_slug": slug,
                    "director_skill": str(r["director_skill"] or ""),
                    "hook_type": str(r["hook_type"] or ""),
                    "created_at": str(r["created_at"] or ""),
                }
            )
            if len(out) >= limit:
                break
        return out

    def update_job(self, job_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get_job(job_id)
        allowed = {
            "status",
            "progress_pct",
            "pid",
            "error",
            "error_code",
            "user_message_vi",
            "suggested_action",
            "recoverable",
            "retry_count",
            "director_skill",
            "hook_type",
            "started_at",
            "finished_at",
        }
        updates: dict[str, Any] = {}
        for k, v in fields.items():
            if k in allowed:
                updates[k] = (1 if v else 0) if k == "recoverable" else v
        if not updates:
            return self.get_job(job_id)
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [job_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE jobs SET {cols} WHERE id = ?", vals)
            conn.commit()
        return self.get_job(job_id)

    def delete_finished_jobs(self, statuses: list[str] | None = None) -> int:
        """Delete only finished jobs (never PENDING/QUEUED/RUNNING)."""
        allowed_finished = {"COMPLETED", "SUCCEEDED", "CANCELLED", "FAILED", "INTERRUPTED"}
        target = [s.upper() for s in (statuses or list(allowed_finished)) if s.upper() in allowed_finished]
        if not target:
            return 0
        placeholders = ", ".join("?" for _ in target)
        with self._lock, self._connect() as conn:
            cur = conn.execute(f"DELETE FROM jobs WHERE status IN ({placeholders})", target)
            conn.commit()
            return cur.rowcount

    def has_active_jobs_for_project(self, project_slug: str) -> bool:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT 1 FROM jobs WHERE project_slug = ? AND status IN ('PENDING', 'QUEUED', 'RUNNING') LIMIT 1",
                (project_slug,),
            ).fetchone()
            return row is not None

    def delete_finished_jobs_for_project(self, project_slug: str) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM jobs WHERE project_slug = ? AND status IN ('COMPLETED', 'SUCCEEDED', 'CANCELLED', 'FAILED', 'INTERRUPTED')",
                (project_slug,),
            )
            conn.commit()
            return cur.rowcount

    def append_log(self, job_id: str, line: str, max_chars: int = 60_000) -> None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT logs FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if not row:
                return
            current = row["logs"] or ""
            updated = (current + line + "\n")[-max_chars:]
            conn.execute("UPDATE jobs SET logs = ? WHERE id = ?", (updated, job_id))
            conn.commit()

    # --- YouTube Channels ---

    def _channel_dict(self, row: sqlite3.Row | None, include_token: bool = False) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["is_verified_audit"] = bool(d.get("is_verified_audit"))
        d["default_description_footer"] = str(d.get("default_description_footer") or "")
        d["default_category_id"] = str(d.get("default_category_id") or "22")
        try:
            parsed_tags = json.loads(d.pop("default_tags_json", "[]") or "[]")
            d["default_tags"] = parsed_tags if isinstance(parsed_tags, list) else []
        except json.JSONDecodeError:
            d["default_tags"] = []
        if not include_token:
            d.pop("encrypted_token", None)
        return d

    def upsert_channel(
        self,
        channel_id: str,
        title: str,
        encrypted_token: str,
        avatar_url: str = "",
    ) -> dict[str, Any]:
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO youtube_channels (id, title, avatar_url, encrypted_token, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'ACTIVE', ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    avatar_url = CASE WHEN excluded.avatar_url != '' THEN excluded.avatar_url ELSE youtube_channels.avatar_url END,
                    encrypted_token = excluded.encrypted_token,
                    status = 'ACTIVE',
                    updated_at = excluded.updated_at
                """,
                (channel_id, title, avatar_url or "", encrypted_token, now, now),
            )
            conn.commit()
        return self.get_channel(channel_id, include_token=False)  # type: ignore[return-value]

    def list_channels(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM youtube_channels ORDER BY created_at DESC").fetchall()
            return [self._channel_dict(r, include_token=False) for r in rows if r is not None]

    def get_channel(self, channel_id: str, include_token: bool = True) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM youtube_channels WHERE id = ?", (channel_id,)).fetchone()
            return self._channel_dict(row, include_token=include_token)

    def update_channel(
        self,
        channel_id: str,
        is_verified_audit: bool | None = None,
        default_language: str | None = None,
        default_description_footer: str | None = None,
        default_tags: list[str] | None = None,
        default_category_id: str | None = None,
    ) -> dict[str, Any] | None:
        updates: dict[str, Any] = {}
        if is_verified_audit is not None:
            updates["is_verified_audit"] = 1 if is_verified_audit else 0
        if default_language is not None:
            updates["default_language"] = default_language
        if default_description_footer is not None:
            updates["default_description_footer"] = default_description_footer
        if default_tags is not None:
            updates["default_tags_json"] = json.dumps(default_tags, ensure_ascii=False)
        if default_category_id is not None:
            updates["default_category_id"] = str(default_category_id).strip() or "22"
        if not updates:
            return self.get_channel(channel_id, include_token=False)
        updates["updated_at"] = utc_now()
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [channel_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE youtube_channels SET {cols} WHERE id = ?", vals)
            conn.commit()
        return self.get_channel(channel_id, include_token=False)

    def update_channel_token(self, channel_id: str, encrypted_token: str, status: str = "ACTIVE") -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE youtube_channels SET encrypted_token = ?, status = ?, updated_at = ? WHERE id = ?",
                (encrypted_token, status, utc_now(), channel_id),
            )
            conn.commit()

    def mark_channel_status(self, channel_id: str, status: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE youtube_channels SET status = ?, updated_at = ? WHERE id = ?",
                (status, utc_now(), channel_id),
            )
            conn.commit()

    def delete_channel(self, channel_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM youtube_channels WHERE id = ?", (channel_id,))
            conn.commit()
            return cur.rowcount > 0

    def get_channel_quota_used(self, channel_id: str, pt_day: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT quota_date_pt, quota_used FROM youtube_channels WHERE id = ?",
                (channel_id,),
            ).fetchone()
            if not row or row["quota_date_pt"] != pt_day:
                return 0
            return int(row["quota_used"] or 0)

    def get_channel_uploads_used(self, channel_id: str, pt_day: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT quota_date_pt, uploads_used_today FROM youtube_channels WHERE id = ?",
                (channel_id,),
            ).fetchone()
            if not row or row["quota_date_pt"] != pt_day:
                return 0
            return int(row["uploads_used_today"] or 0)

    def add_channel_quota_used(self, channel_id: str, pt_day: str, units: int, is_upload: bool = False) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT quota_date_pt, quota_used, uploads_used_today FROM youtube_channels WHERE id = ?",
                (channel_id,),
            ).fetchone()
            same_day = bool(row and row["quota_date_pt"] == pt_day)
            base = int(row["quota_used"] or 0) if same_day else 0
            uploads_base = int(row["uploads_used_today"] or 0) if same_day else 0
            new_total = base + int(units)
            new_uploads = uploads_base + (1 if is_upload else 0)
            conn.execute(
                "UPDATE youtube_channels SET quota_date_pt = ?, quota_used = ?, uploads_used_today = ?, updated_at = ? WHERE id = ?",
                (pt_day, new_total, new_uploads, utc_now(), channel_id),
            )
            conn.commit()
            return new_total

    # --- Publish Schedules ---

    def save_retention(self, video_id: str, snapshot: dict, report: dict | None = None) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO retention_reports(video_id, snapshot_json) VALUES (?, ?)",
                (video_id, json.dumps(snapshot, ensure_ascii=False)),
            )
            if report is not None:
                conn.execute(
                    "UPDATE retention_reports SET report_json=?, imported_at=? WHERE video_id=?",
                    (json.dumps(report, ensure_ascii=False), utc_now(), video_id),
                )
            conn.commit()

    def get_retention(self, video_id: str) -> dict | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM retention_reports WHERE video_id=?", (video_id,)).fetchone()
        if row is None:
            return None
        return {
            "snapshot": json.loads(row["snapshot_json"]),
            "report": json.loads(row["report_json"] or "null"),
            "imported_at": row["imported_at"],
        }

    def retention_summaries(self) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("""
                SELECT s.id, s.project_slug, s.channel_id, s.title, r.video_id, r.imported_at, r.report_json
                FROM retention_reports r JOIN publish_schedules s ON s.youtube_video_id=r.video_id
                WHERE r.report_json IS NOT NULL AND s.status='UPLOADED'
                ORDER BY r.imported_at DESC
            """).fetchall()
        results = []
        seen = set()
        for row in rows:
            item = dict(row)
            if item["video_id"] in seen:
                continue
            seen.add(item["video_id"])
            report = json.loads(item.pop("report_json"))
            item.update({key: report[key] for key in ("style", "topic", "hook_retention_3s", "end_pct")})
            item.update({key: report.get(key) for key in ("duration_sec", "estimated", "mean_retention_pct", "features", "metrics")})
            item["hook_drop_3s"] = report.get("hook_drop_3s")
            results.append(item)
        return results

    def _schedule_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["allow_qa_override"] = bool(d.get("allow_qa_override"))
        d["distribution"] = json.loads(d.pop("distribution_json", "{}") or "{}")
        try:
            d["tags"] = json.loads(d.pop("tags_json") or "[]")
        except json.JSONDecodeError:
            d["tags"] = []
        return d

    def create_schedule(
        self,
        project_slug: str,
        channel_id: str,
        title: str,
        description: str = "",
        tags: list[str] | None = None,
        mode: str = "private_draft",
        scheduled_at: str | None = None,
        status: str = "QUEUED",
        allow_qa_override: bool = False,
        idempotency_key: str | None = None,
        language: str = "",
        first_comment_text: str = "",
        approved_video_sha256: str | None = None,
        distribution: dict | None = None,
    ) -> dict[str, Any]:
        sid = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO publish_schedules (
                    id, project_slug, channel_id, language, title, description, tags_json,
                    mode, scheduled_at, status, allow_qa_override, idempotency_key,
                    first_comment_text, created_at, updated_at, approved_video_sha256, distribution_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    project_slug,
                    channel_id,
                    language or "",
                    title,
                    description,
                    json.dumps(tags or [], ensure_ascii=False),
                    mode,
                    scheduled_at,
                    status,
                    1 if allow_qa_override else 0,
                    idempotency_key,
                    (first_comment_text or "").strip()[:500],
                    now,
                    now,
                    approved_video_sha256,
                    json.dumps(distribution or {}, ensure_ascii=False),
                ),
            )
            conn.commit()
        return self.get_schedule(sid)  # type: ignore[return-value]

    def get_schedule(self, schedule_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM publish_schedules WHERE id = ?", (schedule_id,)).fetchone()
            return self._schedule_dict(row)

    def list_schedules(
        self,
        project_slug: str | None = None,
        limit: int = 100,
        include_skipped: bool = True,
        channel_id: str | None = None,
        uploads_only: bool = False,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM publish_schedules"
        clauses: list[str] = []
        args: list[Any] = []
        if project_slug:
            clauses.append("project_slug = ?")
            args.append(project_slug)
        if channel_id:
            clauses.append("channel_id = ?")
            args.append(channel_id)
        if uploads_only:
            clauses.append("status = 'UPLOADED' AND youtube_video_id != ''")
        if not include_skipped:
            clauses.append("status != 'SKIPPED_DUPLICATE'")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC, rowid DESC LIMIT ?"
        args.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
            return [self._schedule_dict(r) for r in rows if r is not None]

    def update_schedule(self, schedule_id: str, *, expected_status: str | None = None,
                        expected_comment_status: str | None = None, **fields: Any) -> dict[str, Any] | None:
        allowed = {
            "channel_id",
            "language",
            "title",
            "description",
            "mode",
            "scheduled_at",
            "status",
            "youtube_video_id",
            "youtube_privacy_status",
            "youtube_upload_status",
            "youtube_publish_at",
            "youtube_status_reason",
            "last_synced_at",
            "duplicate_of_schedule_id",
            "idempotency_key",
            "allow_qa_override",
            "first_comment_text",
            "first_comment_id",
            "first_comment_posted_at",
            "comment_status",
            "comment_id",
            "comment_error",
            "error",
        }
        updates: dict[str, Any] = {}
        for k, v in fields.items():
            if k == "distribution":
                updates["distribution_json"] = json.dumps(v, ensure_ascii=False)
            elif k == "tags":
                updates["tags_json"] = json.dumps(v or [], ensure_ascii=False)
            elif k in allowed:
                updates[k] = (1 if v else 0) if k == "allow_qa_override" else v
        if not updates:
            return self.get_schedule(schedule_id)
        updates["updated_at"] = utc_now()
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [schedule_id]
        with self._lock, self._connect() as conn:
            condition = "id = ?"
            if expected_status:
                condition += " AND status = ?"
                vals.append(expected_status)
            if expected_comment_status:
                condition += " AND comment_status = ?"
                vals.append(expected_comment_status)
            cur = conn.execute(f"UPDATE publish_schedules SET {cols} WHERE {condition}", vals)
            if not cur.rowcount:
                return None
            conn.commit()
        return self.get_schedule(schedule_id)

    def delete_schedule(self, schedule_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM publish_schedules WHERE id = ?", (schedule_id,))
            conn.commit()
            return cur.rowcount > 0

    def find_uploaded_by_idempotency(self, idempotency_key: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM publish_schedules WHERE idempotency_key = ? AND status = 'UPLOADED'",
                (idempotency_key,),
            ).fetchone()
            return self._schedule_dict(row)

    def claim_comment(self, schedule_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """UPDATE publish_schedules SET comment_status='POSTING', updated_at=?
                   WHERE id=? AND comment_status IN ('PENDING','NONE')
                   AND COALESCE(first_comment_id,'')='' AND COALESCE(comment_id,'')=''""",
                (utc_now(), schedule_id),
            )
            conn.commit()
            return cur.rowcount == 1

    def videos_to_refresh(self, now: datetime) -> list[dict[str, Any]]:
        # Only follow active uploads, recent processing and private videos near release.
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """SELECT * FROM publish_schedules WHERE status='UPLOADED' AND youtube_video_id != ''
                   AND (last_synced_at='' OR julianday(last_synced_at) <= julianday(?) - 2.0/1440)
                   AND (youtube_upload_status IN ('','uploaded') AND julianday(created_at) > julianday(?) - 1
                        OR (youtube_privacy_status='private' AND youtube_upload_status NOT IN ('failed','rejected','deleted','unavailable')
                            AND julianday(COALESCE(NULLIF(youtube_publish_at,''), CASE WHEN last_synced_at='' THEN scheduled_at END))
                                BETWEEN julianday(?) - 1 AND julianday(?) + 2.0/1440))""",
                (now.isoformat(),) * 4,
            ).fetchall()
            return [self._schedule_dict(r) for r in rows]

    def pending_distributions(self) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM publish_schedules
                WHERE status='UPLOADED' AND youtube_video_id != ''
                  AND json_extract(distribution_json, '$.state')='WAITING'
                  AND youtube_upload_status='processed'
                  AND youtube_privacy_status IN ('public','unlisted')
            """).fetchall()
            return [self._schedule_dict(row) for row in rows]

    def list_pending_comment_schedules(self, cutoff_iso: str) -> list[dict[str, Any]]:
        """List uploaded schedules awaiting auto first comment whose scheduled_at <= cutoff_iso."""
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM publish_schedules
                WHERE comment_status = 'PENDING'
                  AND youtube_video_id IS NOT NULL
                  AND youtube_video_id != ''
                  AND first_comment_text != ''
                  AND (comment_id IS NULL OR comment_id = '')
                  AND (first_comment_id IS NULL OR first_comment_id = '')
                  AND COALESCE(NULLIF(youtube_publish_at, ''), scheduled_at) <= ?
                ORDER BY scheduled_at ASC
                """,
                (cutoff_iso,),
            ).fetchall()
            return [self._schedule_dict(r) for r in rows if r is not None]

    # --- Phase 6: Video Metrics ---


    def update_channel_stats(
        self,
        channel_id: str,
        *,
        subscriber_count: int,
        total_view_count: int,
        video_count: int,
        synced_at: str | None = None,
    ) -> None:
        now = synced_at or utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE youtube_channels
                SET subscriber_count = ?, total_view_count = ?, video_count = ?, stats_synced_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (int(subscriber_count), int(total_view_count), int(video_count), now, now, channel_id),
            )
            conn.commit()



    def upsert_video_snapshot(
        self,
        youtube_video_id: str,
        snapshot_date: str,
        *,
        views: int,
        likes: int,
        comments: int,
    ) -> None:
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO video_metric_snapshots (youtube_video_id, snapshot_date, views, likes, comments, synced_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(youtube_video_id, snapshot_date) DO UPDATE SET
                    views = excluded.views,
                    likes = excluded.likes,
                    comments = excluded.comments,
                    synced_at = excluded.synced_at
                """,
                (youtube_video_id, snapshot_date, int(views), int(likes), int(comments), now),
            )
            conn.commit()

    def list_video_snapshots_map(self, youtube_video_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
        if not youtube_video_ids:
            return {}
        placeholders = ",".join("?" for _ in youtube_video_ids)
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT youtube_video_id, snapshot_date, views, likes, comments
                FROM video_metric_snapshots
                WHERE youtube_video_id IN ({placeholders})
                ORDER BY snapshot_date ASC
                """,
                youtube_video_ids,
            ).fetchall()
            out: dict[str, list[dict[str, Any]]] = {}
            for r in rows:
                d = dict(r)
                out.setdefault(d["youtube_video_id"], []).append(d)
            return out


    # --- Phase 6: Content Plans & Items ---

    def _plan_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        try:
            d["insights"] = json.loads(d.pop("insights_json") or "[]")
        except json.JSONDecodeError:
            d["insights"] = []
        return d

    def create_content_plan(self, channel_id: str, mode: str, insights: list[str]) -> dict[str, Any]:
        pid = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO content_plans (id, channel_id, mode, insights_json, status, created_at)
                VALUES (?, ?, ?, ?, 'ACTIVE', ?)
                """,
                (pid, channel_id, mode, json.dumps(insights, ensure_ascii=False), now),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM content_plans WHERE id = ?", (pid,)).fetchone()
            return self._plan_dict(row)  # type: ignore[return-value]

    def list_content_plans(self, channel_id: str | None = None, limit: int = 20) -> list[dict[str, Any]]:
        query = "SELECT * FROM content_plans"
        args: list[Any] = []
        if channel_id:
            query += " WHERE channel_id = ?"
            args.append(channel_id)
        query += " ORDER BY created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
            plans = [self._plan_dict(r) for r in rows if r is not None]
        for p in plans:
            p["items"] = self.list_plan_items(plan_id=p["id"])
        return plans

    def create_content_plan_item(
        self,
        *,
        plan_id: str,
        channel_id: str,
        scheduled_at_utc: str,
        slug: str,
        style_ref: str,
        idea: str,
        hook_angle: str = "",
        target_duration_sec: int = 40,
        rationale: str = "",
        status: str = "PROPOSED",
    ) -> dict[str, Any]:
        iid = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO content_plan_items (
                    id, plan_id, channel_id, scheduled_at_utc, slug, style_ref, idea,
                    hook_angle, target_duration_sec, rationale, status, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    iid,
                    plan_id,
                    channel_id,
                    scheduled_at_utc,
                    slug,
                    style_ref,
                    idea,
                    hook_angle,
                    int(target_duration_sec),
                    rationale,
                    status,
                    now,
                ),
            )
            conn.commit()
        return self.get_plan_item(iid)  # type: ignore[return-value]

    def get_plan_item(self, item_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM content_plan_items WHERE id = ?", (item_id,)).fetchone()
            return dict(row) if row is not None else None

    def list_plan_items(
        self,
        *,
        plan_id: str | None = None,
        channel_id: str | None = None,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM content_plan_items"
        clauses: list[str] = []
        args: list[Any] = []
        if plan_id:
            clauses.append("plan_id = ?")
            args.append(plan_id)
        if channel_id:
            clauses.append("channel_id = ?")
            args.append(channel_id)
        if status:
            clauses.append("status = ?")
            args.append(status)
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY scheduled_at_utc ASC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
            return [dict(r) for r in rows]

    def update_plan_item(self, item_id: str, **fields: Any) -> dict[str, Any] | None:
        allowed = {
            "scheduled_at_utc",
            "slug",
            "style_ref",
            "idea",
            "hook_angle",
            "target_duration_sec",
            "rationale",
            "status",
            "project_slug",
            "schedule_id",
            "last_error",
        }
        updates = {k: v for k, v in fields.items() if k in allowed}
        if not updates:
            return self.get_plan_item(item_id)
        updates["updated_at"] = utc_now()
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [item_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE content_plan_items SET {cols} WHERE id = ?", vals)
            conn.commit()
        return self.get_plan_item(item_id)

    def approve_all_plan_items(self, plan_id: str) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE content_plan_items SET status = 'APPROVED', updated_at = ? WHERE plan_id = ? AND status = 'PROPOSED'",
                (utc_now(), plan_id),
            )
            conn.commit()
            return cur.rowcount

    def count_produced_today(self, channel_id: str, date_prefix_utc: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM content_plan_items
                WHERE channel_id = ?
                  AND status IN ('PRODUCING', 'READY', 'SCHEDULED')
                  AND updated_at LIKE ?
                """,
                (channel_id, f"{date_prefix_utc}%"),
            ).fetchone()
            return int(row["cnt"] or 0) if row else 0

    # --- Phase 6: Channel Autopilot Config ---



    # --- Radar Xu hướng: trend_sources / trend_items / trend_briefs / trend_quota_daily ---

    def _trend_source_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["enabled"] = bool(d.get("enabled"))
        d["is_preset"] = bool(d.get("is_preset"))
        return d

    def seed_trend_sources(self, presets: list[dict[str, Any]]) -> int:
        now = utc_now()
        inserted = 0
        with self._lock, self._connect() as conn:
            for p in presets:
                sid = uuid.uuid4().hex[:12]
                cur = conn.execute(
                    """
                    INSERT OR IGNORE INTO trend_sources (
                        id, source_type, name, identifier, language, group_tag, notes,
                        enabled, is_preset, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        sid,
                        str(p["source_type"]),
                        str(p["name"]),
                        str(p["identifier"]),
                        str(p.get("language") or "en"),
                        str(p.get("group_tag") or ""),
                        str(p.get("notes") or ""),
                        1 if p.get("enabled") else 0,
                        1 if p.get("is_preset", True) else 0,
                        now,
                    ),
                )
                inserted += cur.rowcount
            conn.commit()
        return inserted

    def list_trend_sources(
        self,
        *,
        source_type: str | None = None,
        enabled_only: bool = False,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM trend_sources"
        clauses: list[str] = []
        args: list[Any] = []
        if source_type:
            clauses.append("source_type = ?")
            args.append(source_type)
        if enabled_only:
            clauses.append("enabled = 1")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY is_preset DESC, enabled DESC, source_type ASC, name ASC"
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
        return [self._trend_source_dict(r) for r in rows if r is not None]  # type: ignore[misc]

    def get_trend_source(self, source_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM trend_sources WHERE id = ?", (source_id,)).fetchone()
        return self._trend_source_dict(row)

    def create_trend_source(
        self,
        *,
        source_type: str,
        name: str,
        identifier: str,
        language: str = "en",
        group_tag: str = "",
        notes: str = "",
        enabled: bool = True,
    ) -> dict[str, Any]:
        sid = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO trend_sources (
                    id, source_type, name, identifier, language, group_tag, notes,
                    enabled, is_preset, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (sid, source_type, name, identifier, language, group_tag, notes, 1 if enabled else 0, now),
            )
            conn.commit()
        return self.get_trend_source(sid)  # type: ignore[return-value]

    def update_trend_source(self, source_id: str, **fields: Any) -> dict[str, Any] | None:
        allowed = {
            "name", "identifier", "resolved_channel_id", "uploads_playlist_id",
            "language", "group_tag", "notes", "enabled",
            "last_fetched_at", "last_status", "last_error",
        }
        updates: dict[str, Any] = {}
        for k, v in fields.items():
            if k in allowed and v is not None:
                updates[k] = (1 if v else 0) if k == "enabled" else v
        if not updates:
            return self.get_trend_source(source_id)
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [source_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE trend_sources SET {cols} WHERE id = ?", vals)
            conn.commit()
        return self.get_trend_source(source_id)

    def delete_trend_source(self, source_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM trend_sources WHERE id = ?", (source_id,))
            conn.commit()
            return cur.rowcount > 0

    def _trend_item_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["is_short_candidate"] = bool(d.get("is_short_candidate"))
        try:
            d["top_comments"] = json.loads(d.pop("top_comments_json", "[]") or "[]")
        except json.JSONDecodeError:
            d["top_comments"] = []
        raw_bd = d.pop("score_breakdown_json", "{}")
        try:
            bd = json.loads(raw_bd or "{}")
            d["score_breakdown"] = bd if isinstance(bd, dict) and bd else None
        except json.JSONDecodeError:
            d["score_breakdown"] = None
        return d

    def upsert_trend_item(self, item: dict[str, Any]) -> dict[str, Any]:
        ext_id = str(item["external_id"])
        comments_json = json.dumps(list(item.get("top_comments") or [])[:5], ensure_ascii=False)
        breakdown_json = json.dumps(item.get("score_breakdown") or {}, ensure_ascii=False)
        with self._lock, self._connect() as conn:
            existing = conn.execute("SELECT id FROM trend_items WHERE external_id = ?", (ext_id,)).fetchone()
            item_id = existing["id"] if existing else uuid.uuid4().hex[:12]
            conn.execute(
                """
                INSERT INTO trend_items (
                    id, source_id, source_type, external_id, title, url, summary_raw,
                    author, language, published_at, duration_s, is_short_candidate,
                    views, likes, comments, top_comments_json,
                    velocity_score, engagement_rate, rank_score, score_breakdown_json, cluster_id,
                    fetched_at, expires_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(external_id) DO UPDATE SET
                    summary_raw = CASE WHEN excluded.summary_raw != '' THEN excluded.summary_raw ELSE trend_items.summary_raw END,
                    views = excluded.views,
                    likes = excluded.likes,
                    comments = excluded.comments,
                    top_comments_json = CASE WHEN excluded.top_comments_json != '[]' THEN excluded.top_comments_json ELSE trend_items.top_comments_json END,
                    velocity_score = excluded.velocity_score,
                    engagement_rate = excluded.engagement_rate,
                    rank_score = excluded.rank_score,
                    score_breakdown_json = CASE WHEN excluded.score_breakdown_json != '{}' THEN excluded.score_breakdown_json ELSE trend_items.score_breakdown_json END,
                    fetched_at = excluded.fetched_at,
                    expires_at = excluded.expires_at
                """,
                (
                    item_id,
                    str(item.get("source_id") or ""),
                    str(item.get("source_type") or ""),
                    ext_id,
                    str(item.get("title") or ""),
                    str(item.get("url") or ""),
                    str(item.get("summary_raw") or ""),
                    str(item.get("author") or ""),
                    str(item.get("language") or "en"),
                    str(item.get("published_at") or ""),
                    int(item.get("duration_s") or 0),
                    1 if item.get("is_short_candidate") else 0,
                    int(item.get("views") or 0),
                    int(item.get("likes") or 0),
                    int(item.get("comments") or 0),
                    comments_json,
                    float(item.get("velocity_score") or 0),
                    float(item.get("engagement_rate") or 0),
                    float(item.get("rank_score") or 0),
                    breakdown_json,
                    str(item.get("cluster_id") or ""),
                    str(item.get("fetched_at") or utc_now()),
                    str(item.get("expires_at") or utc_now()),
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM trend_items WHERE id = ?", (item_id,)).fetchone()
        return self._trend_item_dict(row)  # type: ignore[return-value]

    def update_trend_item_cluster(self, item_id: str, cluster_id: str) -> None:
        with self._lock, self._connect() as conn:
            conn.execute("UPDATE trend_items SET cluster_id = ? WHERE id = ?", (cluster_id, item_id))
            conn.commit()

    def list_trend_items(
        self,
        *,
        limit: int = 100,
        include_expired: bool = False,
        now_iso: str | None = None,
    ) -> list[dict[str, Any]]:
        cutoff = now_iso or utc_now()
        query = "SELECT * FROM trend_items"
        args: list[Any] = []
        if not include_expired:
            query += " WHERE expires_at > ?"
            args.append(cutoff)
        query += " ORDER BY rank_score DESC, fetched_at DESC LIMIT ?"
        args.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
        return [self._trend_item_dict(r) for r in rows if r is not None]  # type: ignore[misc]

    def purge_expired_trend_items(self, now_iso: str | None = None) -> int:
        cutoff = now_iso or utc_now()
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM trend_items WHERE expires_at <= ?", (cutoff,))
            conn.commit()
            return cur.rowcount

    def _trend_brief_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        d = dict(row)
        d["is_duplicate_of_project"] = bool(d.get("is_duplicate_of_project"))
        for col in ("audience_questions", "key_facts", "source_item_ids", "source_links"):
            raw = d.pop(f"{col}_json", "[]")
            try:
                val = json.loads(raw or "[]")
                d[col] = val if isinstance(val, list) else []
            except json.JSONDecodeError:
                d[col] = []
        raw_bd = d.pop("score_breakdown_json", "{}")
        try:
            bd = json.loads(raw_bd or "{}")
            d["score_breakdown"] = bd if isinstance(bd, dict) and bd else None
        except json.JSONDecodeError:
            d["score_breakdown"] = None
        return d

    def create_trend_brief(self, brief: dict[str, Any]) -> dict[str, Any]:
        bid = uuid.uuid4().hex[:12]
        now = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO trend_briefs (
                    id, run_id, topic_title, angle_vi, hook_pattern,
                    audience_questions_json, key_facts_json, source_item_ids_json, source_links_json,
                    niche_tag, trend_score, score_breakdown_json, is_duplicate_of_project, duplicate_project_slug,
                    status, used_project_slug, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    bid,
                    str(brief.get("run_id") or ""),
                    str(brief.get("topic_title") or ""),
                    str(brief.get("angle_vi") or ""),
                    str(brief.get("hook_pattern") or ""),
                    json.dumps(list(brief.get("audience_questions") or []), ensure_ascii=False),
                    json.dumps(list(brief.get("key_facts") or []), ensure_ascii=False),
                    json.dumps(list(brief.get("source_item_ids") or []), ensure_ascii=False),
                    json.dumps(list(brief.get("source_links") or []), ensure_ascii=False),
                    str(brief.get("niche_tag") or "tech_ai"),
                    float(brief.get("trend_score") or 0),
                    json.dumps(brief.get("score_breakdown") or {}, ensure_ascii=False),
                    1 if brief.get("is_duplicate_of_project") else 0,
                    str(brief.get("duplicate_project_slug") or ""),
                    str(brief.get("status") or "new"),
                    str(brief.get("used_project_slug") or ""),
                    now,
                ),
            )
            conn.commit()
        return self.get_trend_brief(bid)  # type: ignore[return-value]

    def get_trend_brief(self, brief_id: str) -> dict[str, Any] | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM trend_briefs WHERE id = ?", (brief_id,)).fetchone()
        return self._trend_brief_dict(row)

    def list_trend_briefs(
        self,
        *,
        status: str | None = None,
        niche_tag: str | None = None,
        hide_duplicates: bool = False,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM trend_briefs"
        clauses: list[str] = []
        args: list[Any] = []
        if status:
            clauses.append("status = ?")
            args.append(status)
        if niche_tag:
            clauses.append("niche_tag = ?")
            args.append(niche_tag)
        if hide_duplicates:
            clauses.append("is_duplicate_of_project = 0")
        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY trend_score DESC, created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query, args).fetchall()
        return [self._trend_brief_dict(r) for r in rows if r is not None]  # type: ignore[misc]

    def update_trend_brief(self, brief_id: str, **fields: Any) -> dict[str, Any] | None:
        allowed = {"status", "used_project_slug"}
        updates = {k: v for k, v in fields.items() if k in allowed and v is not None}
        if not updates:
            return self.get_trend_brief(brief_id)
        cols = ", ".join(f"{k} = ?" for k in updates)
        vals = list(updates.values()) + [brief_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE trend_briefs SET {cols} WHERE id = ?", vals)
            conn.commit()
        return self.get_trend_brief(brief_id)

    def get_trend_quota_today(self, pt_day: str) -> dict[str, int]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT search_calls_used, read_units_used FROM trend_quota_daily WHERE quota_date_pt = ?",
                (pt_day,),
            ).fetchone()
        if not row:
            return {"search_calls_used": 0, "read_units_used": 0}
        return {
            "search_calls_used": int(row["search_calls_used"] or 0),
            "read_units_used": int(row["read_units_used"] or 0),
        }

    def add_trend_quota(self, pt_day: str, search_calls: int = 0, read_units: int = 0) -> dict[str, int]:
        now = utc_now()
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT search_calls_used, read_units_used FROM trend_quota_daily WHERE quota_date_pt = ?",
                (pt_day,),
            ).fetchone()
            s_total = (int(row["search_calls_used"] or 0) if row else 0) + int(search_calls)
            r_total = (int(row["read_units_used"] or 0) if row else 0) + int(read_units)
            conn.execute(
                """
                INSERT INTO trend_quota_daily (quota_date_pt, search_calls_used, read_units_used, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(quota_date_pt) DO UPDATE SET
                    search_calls_used = excluded.search_calls_used,
                    read_units_used = excluded.read_units_used,
                    updated_at = excluded.updated_at
                """,
                (pt_day, s_total, r_total, now),
            )
            conn.commit()
        return {"search_calls_used": s_total, "read_units_used": r_total}

    # --- Channel Growth Goals ---

    def _channel_goal_dict(self, channel_id: str, row: sqlite3.Row | None) -> dict[str, Any]:
        if row is None:
            return {
                "channel_id": channel_id,
                "target_videos_per_week": 7,
                "primary_styles": [],
                "subscriber_goal": 1000,
                "views_90d_goal": 10000000,
                "notes": "",
                "updated_at": "",
            }
        try:
            styles = json.loads(row["primary_styles_json"] or "[]")
            if not isinstance(styles, list):
                styles = []
        except json.JSONDecodeError:
            styles = []
        return {
            "channel_id": str(row["channel_id"]),
            "target_videos_per_week": int(row["target_videos_per_week"] or 7),
            "primary_styles": [str(s) for s in styles if str(s).strip()],
            "subscriber_goal": int(row["subscriber_goal"] or 1000),
            "views_90d_goal": int(row["views_90d_goal"] or 10000000),
            "notes": str(row["notes"] or ""),
            "updated_at": str(row["updated_at"] or ""),
        }

    def get_channel_goal(self, channel_id: str) -> dict[str, Any]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM channel_goals WHERE channel_id = ?",
                (channel_id,),
            ).fetchone()
        return self._channel_goal_dict(channel_id, row)

    def upsert_channel_goal(
        self,
        channel_id: str,
        *,
        target_videos_per_week: int | None = None,
        primary_styles: list[str] | None = None,
        subscriber_goal: int | None = None,
        views_90d_goal: int | None = None,
        notes: str | None = None,
    ) -> dict[str, Any]:
        current = self.get_channel_goal(channel_id)
        vpw = current["target_videos_per_week"] if target_videos_per_week is None else int(target_videos_per_week)
        vpw = max(1, min(21, vpw))
        styles = current["primary_styles"] if primary_styles is None else [
            str(s).strip() for s in primary_styles if str(s).strip()
        ]
        sub_goal = current["subscriber_goal"] if subscriber_goal is None else int(subscriber_goal)
        sub_goal = max(10, sub_goal)
        views_goal = current["views_90d_goal"] if views_90d_goal is None else int(views_90d_goal)
        views_goal = max(1000, views_goal)
        note_val = current["notes"] if notes is None else str(notes)[:500]
        now = utc_now()

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO channel_goals (
                    channel_id, target_videos_per_week, primary_styles_json,
                    subscriber_goal, views_90d_goal, notes, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(channel_id) DO UPDATE SET
                    target_videos_per_week = excluded.target_videos_per_week,
                    primary_styles_json = excluded.primary_styles_json,
                    subscriber_goal = excluded.subscriber_goal,
                    views_90d_goal = excluded.views_90d_goal,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    channel_id,
                    vpw,
                    json.dumps(styles, ensure_ascii=False),
                    sub_goal,
                    views_goal,
                    note_val,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute(
                "SELECT * FROM channel_goals WHERE channel_id = ?",
                (channel_id,),
            ).fetchone()
        return self._channel_goal_dict(channel_id, row)
