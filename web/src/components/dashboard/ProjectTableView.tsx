import { useState } from "react";
import { Link } from "react-router-dom";
import { Archive, ArchiveRestore, CopyPlus, Download, ExternalLink, Film, MoreHorizontal, Trash2 } from "lucide-react";
import type { ProjectSummary, PublishSchedule } from "../../types";
import { projectActivity, youtubeLink } from "../../lib/projectActivity";
import { StatusBadge, type BadgeTone } from "../StatusBadge";
import { videoStatus, vnTime } from "../YouTubeStatus";

type Activity = ReturnType<typeof projectActivity>;

function statusFor(project: ProjectSummary, activity: Activity): { label: string; tone: BadgeTone; detail?: string } {
  const { main, rendered, qa, review } = activity;
  if (main) {
    const { label, tone } = videoStatus(main);
    if (main.distribution?.state === "FAILED" || main.distribution?.state === "PARTIAL") {
      return { label: "Lỗi đồng bộ", tone: "danger", detail: main.distribution.error };
    }
    if (main.comment_status === "FAILED") return { label: "Lỗi bình luận", tone: "warning", detail: main.comment_error };
    if (main.status === "QUEUED") return { label: "Chờ tải lên", tone: "info" };
    if (main.status === "DRAFT") return { label: "Bản nháp", tone: "neutral" };
    if (main.status === "UPLOADED" && !main.youtube_video_id) return { label: "Thiếu mã YouTube", tone: "warning" };
    const detail = main.error || (main.youtube_status_reason !== "missing" && main.youtube_status_reason) || (main.youtube_publish_at && main.youtube_privacy_status !== "public"
      ? vnTime(main.youtube_publish_at) + " · GMT+7" : "");
    return { label, tone, detail };
  }
  if (project.needs_rerender) return { label: "Cần dựng lại", tone: "warning" };
  if (qa === "failed") return { label: "Cần sửa", tone: "danger" };
  if (!rendered) return { label: "Đang làm", tone: "neutral", detail: project.scene_count
    ? `${project.images_ready}/${project.scene_count} cảnh có ảnh` : undefined };
  if (review?.approved) return { label: "Sẵn sàng đăng", tone: "success" };
  if (review?.blocked && review.score == null) return { label: "Chờ AI kiểm tra", tone: "warning" };
  if (review?.blocked) return { label: "Cần xem lại", tone: "warning",
    detail: `AI ${review.score}/10 · ${review.issues} cảnh cần xem` };
  return { label: "Chờ duyệt", tone: "info", detail: qa === "warning" ? "Có lưu ý QA" : undefined };
}

function History({ entries, channels }: { entries: PublishSchedule[]; channels: Map<string, string> }) {
  return <details className="col-span-full text-xs text-[var(--studio-muted)]">
    <summary className="cursor-pointer w-fit font-medium">
      Lịch sử tải lên · {entries.length} lượt
    </summary>
    {entries.map(s => {
      const link = youtubeLink(s);
      return <div key={s.id} className="flex flex-wrap items-center gap-2 py-2 border-t border-[var(--studio-border)]">
        <span className="font-semibold text-[var(--studio-title)]">{s.title}</span>
        <span>{channels.get(s.channel_id) || s.channel_id} · {vnTime(s.created_at)}</span>
        <StatusBadge {...videoStatus(s)} />
        {s.error && <span className="break-words">{s.error}</span>}
        {s.youtube_publish_at && <span>Phát lúc {vnTime(s.youtube_publish_at)} · GMT+7</span>}
        {link && <a className="text-[var(--studio-accent)]" href={link.href} rel="noopener noreferrer" target="_blank">
          {link.label} ↗
        </a>}
      </div>;
    })}
  </details>;
}

export function ProjectTableView({
  project, activity, channels, grid, batch, selected, busy, onSelect, onArchive, onDelete, onSequel, onCheckQa,
}: {
  project: ProjectSummary;
  activity: Activity;
  channels: Map<string, string>;
  grid: boolean;
  batch: boolean;
  selected: boolean;
  busy: boolean;
  onSelect: () => void;
  onArchive: () => void;
  onDelete: () => void;
  onSequel: () => void;
  onCheckQa: () => void;
}) {
  const [open, setOpen] = useState(false);
  const { main, review, rendered, history, current } = activity;
  const status = statusFor(project, activity);
  const base = "/projects/" + encodeURIComponent(project.slug);
  const local = base + (main ? "?step=publish&channel=" + encodeURIComponent(main.channel_id)
    : project.needs_rerender ? "?step=render" : review?.approved ? "?step=publish" : rendered ? "?step=review" : "");
  const qaExpired = Boolean(rendered && !project.needs_rerender && main?.status === "FAILED" &&
    main.error?.match(/chạy lại QA|thay đổi sau khi kiểm tra/i));
  const link = main && !project.archived && !qaExpired ? youtubeLink(main) : null;
  const action = project.archived ? "Khôi phục" : qaExpired ? "Chạy lại QA"
    : main ? "Xem phát hành" : project.needs_rerender ? "Dựng lại" : review?.approved ? "Đăng YouTube"
    : review?.blocked || activity.qa === "failed" ? "Xem cảnh cần sửa" : rendered ? "Duyệt video" : "Tiếp tục dựng";
  const thumb = project.thumbnail_url || (main?.youtube_video_id
    ? "https://i.ytimg.com/vi/" + encodeURIComponent(main.youtube_video_id) + "/hqdefault.jpg" : null);
  const menuItem = "flex items-center gap-2 w-full rounded-lg px-3 py-2 text-left hover:bg-[var(--studio-surface-2)]";
  const primary = "inline-flex items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-[13px] font-semibold text-[var(--studio-accent)] hover:bg-[var(--studio-accent-soft)]";
  return (
    <article className={`relative grid gap-3 items-center p-3 sm:p-4 ${grid
      ? "studio-card grid-cols-[minmax(0,1fr)_auto] content-start"
      : "grid-cols-[64px_minmax(0,1fr)_auto] sm:grid-cols-[88px_minmax(0,1fr)_auto] lg:grid-cols-[88px_minmax(0,1fr)_minmax(160px,0.65fr)_auto_auto]"} ${selected ? "bg-[var(--studio-accent-soft)]" : ""}`}>
      <div className={`relative overflow-hidden rounded-lg bg-[var(--studio-surface-2)] grid place-items-center ${grid ? "col-span-full aspect-video" : "aspect-[4/3]"}`}>
        {thumb ? <img loading="lazy" alt="" src={thumb} className="w-full h-full object-cover" />
          : <Film size={22} className="text-[var(--studio-muted)]" />}
        {batch && <input type="checkbox" checked={selected} onChange={onSelect}
          aria-label={`Chọn ${project.title}`} className="absolute top-2 left-2 w-5 h-5 accent-[var(--studio-accent)]" />}
      </div>
      <div className={grid ? "col-span-full" : "min-w-0"}>
        {batch ? <button type="button" onClick={onSelect} className="font-semibold text-left break-words">{project.title}</button>
          : <Link to={base} className="block text-[14px] font-semibold leading-snug break-words text-[var(--studio-title)] hover:text-[var(--studio-accent)]">
            {project.title}
          </Link>}
        <div className="mt-1 text-xs text-[var(--studio-muted)] break-words">
          {main ? channels.get(main.channel_id) || main.channel_id : project.updated_at > 0 && vnTime(new Date(project.updated_at * 1000).toISOString())}
          {current.length > 1 && ` · ${current.length} kênh`}
        </div>
      </div>
      <div className={grid ? "col-span-full" : "col-start-2 col-span-2 lg:col-auto"}>
        <StatusBadge {...status} dot />
        {status.detail && <p className="mt-1 text-xs text-[var(--studio-muted)] break-words">{status.detail}</p>}
      </div>
      <div className={grid ? "" : "col-start-2 lg:col-auto"}>
        {batch ? <button type="button" onClick={onSelect} className={primary}>{selected ? "Bỏ chọn" : "Chọn"}</button>
          : link ? <a href={link.href} target="_blank" rel="noopener noreferrer" className={primary}>
            {link.label}<ExternalLink size={14} />
          </a>
          : project.archived ? <button type="button" onClick={onArchive} disabled={busy} className={primary}>{action}</button>
          : qaExpired ? <button type="button" disabled={busy} onClick={onCheckQa} className={primary}>{action}</button>
          : <Link to={local} className={primary}>{action}</Link>}
      </div>
      {!batch && <div className={`relative ${grid ? "" : "col-start-3 row-start-1 lg:col-auto lg:row-auto"}`}
        onBlur={e => { if (!e.currentTarget.contains(e.relatedTarget)) setOpen(false); }}
        onKeyDown={e => { if (e.key === "Escape") setOpen(false); }}>
        <button type="button" aria-label={`Thao tác với ${project.title}`} aria-expanded={open}
          onClick={() => setOpen(!open)} className="rounded-lg p-2 hover:bg-[var(--studio-surface-2)]">
          <MoreHorizontal size={18} />
        </button>
        {open && <div className="absolute right-0 top-full z-20 w-48 rounded-xl bg-[var(--studio-surface)] shadow-xl border border-[var(--studio-border)] p-1.5 text-sm">
          <Link to={base} className={menuItem}>Mở dự án</Link>
          {rendered && <Link to={base + "?step=review"} className={menuItem}>Xem QA</Link>}
          {project.output_url && <a href={project.output_url} download className={menuItem}><Download size={15} />Tải MP4</a>}
          <button type="button" className={menuItem} onClick={() => { setOpen(false); onSequel(); }}><CopyPlus size={15} />Làm phần 2</button>
          <button type="button" disabled={busy} className={menuItem} onClick={() => { setOpen(false); onArchive(); }}>
            {project.archived ? <ArchiveRestore size={15} /> : <Archive size={15} />}
            {project.archived ? "Khôi phục" : "Tạm cất"}
          </button>
          <button type="button" className={menuItem + " text-[var(--studio-danger)]"} onClick={() => { setOpen(false); onDelete(); }}>
            <Trash2 size={15} />Xóa vĩnh viễn
          </button>
        </div>}
      </div>}
      {!batch && history.length > 1 && <History entries={history} channels={channels} />}
    </article>
  );
}
