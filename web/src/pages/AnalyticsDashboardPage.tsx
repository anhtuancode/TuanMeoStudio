import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  Film,
  Play,
  Plus,
  PlusCircle,
  RefreshCw,
} from "lucide-react";
import type { ProjectSummary } from "../types";
import { api } from "../api";
import { vnTime } from "../components/YouTubeStatus";
import { formatDurationClock } from "../lib/viLabels";
import { getStyleDisplayMeta } from "../lib/styleMeta";
import { ownedSkills } from "../components/StudioSkills";

type HistoryExport = {
  id: string;
  folder: string;
  variant: string;
  title: string;
  duration_s: number;
  size_mb: number;
  qa_status: string;
  updated_at: number;
  video_url: string;
  thumb_url?: string | null;
};

export default function AnalyticsDashboardPage() {
  const overviewQ = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => api.getDashboardOverview(),
  });
  const projectsQ = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
    staleTime: 30_000,
  });
  const schedulesQ = useQuery({
    queryKey: ["schedules"],
    queryFn: () => api.listSchedules(),
    refetchInterval: 15000,
  });
  const historyQ = useQuery<{ exports: HistoryExport[] }>({
    queryKey: ["history-exports"],
    queryFn: async () => {
      const r = await fetch("/api/history/exports");
      return r.ok ? r.json() : { exports: [] };
    },
    staleTime: 30_000,
  });

  const ov = overviewQ.data;
  const channels = ov?.channels ?? [];
  const activeChannel = channels.find((c) => c.id === ov?.selected_channel_id) ?? channels[0];
  const funnel = ov?.funnel;
  const actions = ov?.actions_today ?? [];
  const activeProjects = useMemo(
    () => (projectsQ.data?.projects ?? []).filter((p) => !p.archived),
    [projectsQ.data]
  );
  const historyExports = historyQ.data?.exports ?? [];
  const uploadedSchedules = (schedulesQ.data?.schedules ?? [])
    .filter((s) => s.status === "UPLOADED" && s.youtube_video_id)
    .slice(0, 8);

  const projectBySlug = useMemo(() => {
    const map = new Map<string, ProjectSummary>();
    for (const p of activeProjects) map.set(p.slug, p);
    return map;
  }, [activeProjects]);

  const qaAttentionCount =
    (funnel?.failed_schedules ?? 0) +
    activeProjects.filter((p) => p.needs_rerender || p.qa_status === "failed").length;
  const inProgressCount = activeProjects.filter((p) => !p.has_output).length;
  const readyCount = activeProjects.filter((p) => p.has_output).length + historyExports.length;

  const recentRows = useMemo(() => {
    type Row = {
      key: string;
      title: string;
      skillLabel: string;
      thumb?: string | null;
      channel: string;
      statusLabel: string;
      statusTone: "success" | "warning" | "danger" | "info" | "neutral";
      updatedAt: number;
      timeText: string;
      to: string;
      ytUrl?: string;
    };
    const rows: Row[] = [];
    for (const s of uploadedSchedules) {
      const p = projectBySlug.get(s.project_slug);
      rows.push({
        key: `yt-${s.id}`,
        title: s.title || p?.title || s.project_slug,
        skillLabel: p?.style_ref ? getStyleDisplayMeta(p.style_ref).title : "Shorts Người Que",
        thumb: p?.thumbnail_url || (s.youtube_video_id ? `https://i.ytimg.com/vi/${s.youtube_video_id}/hqdefault.jpg` : null),
        channel: activeChannel?.title || "YouTube",
        statusLabel: s.youtube_privacy_status === "public" ? "Đã công khai" : s.youtube_publish_at ? "Đã hẹn giờ đăng" : "Riêng tư",
        statusTone: s.youtube_privacy_status === "public" ? "success" : s.youtube_publish_at ? "info" : "neutral",
        updatedAt: Date.parse(s.updated_at || s.created_at) || 0,
        timeText: s.youtube_publish_at ? vnTime(s.youtube_publish_at) : vnTime(s.updated_at || s.created_at),
        to: `/projects/${encodeURIComponent(s.project_slug)}`,
        ytUrl: s.youtube_video_id ? `https://www.youtube.com/watch?v=${encodeURIComponent(s.youtube_video_id)}` : undefined,
      });
    }
    for (const p of activeProjects.slice(0, 8)) {
      if (rows.some((r) => r.to === `/projects/${encodeURIComponent(p.slug)}`)) continue;
      rows.push({
        key: `proj-${p.slug}`,
        title: p.title || p.slug,
        skillLabel: p.style_ref ? getStyleDisplayMeta(p.style_ref).title : "Shorts Người Que",
        thumb: p.thumbnail_url,
        channel: activeChannel?.title || "Local",
        statusLabel: p.needs_rerender ? "Cần dựng lại" : p.qa_status === "failed" ? "Cần sửa QA" : p.has_output ? "Sẵn sàng đăng" : "Đang sản xuất",
        statusTone: p.qa_status === "failed" ? "danger" : p.needs_rerender ? "warning" : p.has_output ? "success" : "neutral",
        updatedAt: (p.updated_at || 0) * 1000,
        timeText: `${p.scene_count} cảnh`,
        to: `/projects/${encodeURIComponent(p.slug)}`,
      });
    }
    for (const h of historyExports.slice(0, 4)) {
      rows.push({
        key: `hist-${h.id}`,
        title: `${h.title} (${h.variant === "film" ? "20p" : h.variant === "film-25" ? "25p" : h.variant === "film-30" ? "30p" : h.variant})`,
        skillLabel: "Miêu Sử Quán",
        thumb: h.thumb_url,
        channel: "Miêu Sử Quán",
        statusLabel: h.qa_status === "passed" ? "QA đạt · Sẵn sàng" : "Đã xuất",
        statusTone: "success",
        updatedAt: h.updated_at * 1000,
        timeText: formatDurationClock(h.duration_s),
        to: "/videos?filter=all",
      });
    }
    return rows.sort((a, b) => b.updatedAt - a.updatedAt).slice(0, 8);
  }, [uploadedSchedules, activeProjects, historyExports, projectBySlug, activeChannel]);

  const toneClass: Record<string, string> = {
    success: "bg-[var(--studio-success-soft)] text-[var(--studio-success)]",
    warning: "bg-[var(--studio-warning-soft)] text-[var(--studio-warning)]",
    danger: "bg-[var(--studio-danger-soft)] text-[var(--studio-danger)]",
    info: "bg-[var(--studio-info-soft)] text-[var(--studio-info)]",
    neutral: "bg-[var(--studio-surface-2)] text-[var(--studio-muted)]",
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
            Tổng quan sản xuất
          </h1>
          <p className="text-[13.5px] text-[var(--studio-muted)] mt-1">
            Theo dõi tiến độ flow tạo video và lịch xuất bản theo kênh
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {activeChannel && (
            <span className="studio-badge !py-2 !px-3.5 text-[12.5px]">
              <span className="w-2 h-2 rounded-full bg-[var(--studio-success)]" />
              {activeChannel.title}
            </span>
          )}
          <Link
            to="/new"
            className="studio-btn-primary inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-[13.5px] font-semibold"
          >
            <Plus className="w-4 h-4" strokeWidth={2.3} />
            Tạo video mới
          </Link>
        </div>
      </div>

      {/* 4 Operational KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Đang sản xuất</span>
            <RefreshCw className="w-4 h-4 text-[var(--studio-info)]" strokeWidth={1.8} />
          </div>
          <div className="text-[30px] leading-none font-bold text-[var(--studio-title)] tabular-nums">
            {activeProjects.length + historyExports.length}
          </div>
          <div className="text-[12.5px] text-[var(--studio-muted)]">
            {inProgressCount} đang dựng · {readyCount} đã xuất MP4
          </div>
        </div>

        <div
          className={`studio-card p-5 space-y-2 ${
            qaAttentionCount > 0 ? "!border-[var(--studio-accent)]/60 bg-[var(--studio-accent-soft)]/25" : ""
          }`}
        >
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-accent)]">
            <span>Cần xử lý &amp; QA</span>
            <span className="w-6 h-6 rounded-lg bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] grid place-items-center">
              <AlertTriangle className="w-3.5 h-3.5" strokeWidth={2} />
            </span>
          </div>
          <div className="text-[30px] leading-none font-bold text-[var(--studio-accent)] tabular-nums">
            {qaAttentionCount}
          </div>
          <div className="text-[12.5px] text-[var(--studio-muted)]">
            {qaAttentionCount === 0 ? "Tất cả đều đạt QA" : `${funnel?.failed_schedules ?? 0} lỗi đồng bộ · kiểm tra ngay`}
          </div>
        </div>

        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Đã hẹn giờ đăng</span>
            <CalendarClock className="w-4 h-4 text-[var(--studio-info)]" strokeWidth={1.8} />
          </div>
          <div className="text-[30px] leading-none font-bold text-[var(--studio-title)] tabular-nums">
            {funnel?.scheduled ?? 0}
          </div>
          <div className="text-[12.5px] text-[var(--studio-info)] truncate">
            {activeChannel?.title ?? "Chưa kết nối kênh"}
          </div>
        </div>

        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Đã đăng YouTube</span>
            <CheckCircle2 className="w-4 h-4 text-[var(--studio-success)]" strokeWidth={1.9} />
          </div>
          <div className="text-[30px] leading-none font-bold text-[var(--studio-success)] tabular-nums">
            {ov?.channel_health?.tracked_videos ?? 0}
          </div>
          <div className="text-[12.5px] text-[var(--studio-muted)]">
            {funnel?.public ?? 0} công khai · {funnel?.private_draft ?? 0} riêng tư
          </div>
        </div>
      </div>

      {/* Middle 2-Column Row: Quick Skills + Urgent Actions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Left 2/3: Skill của bạn (Chạy nhanh) */}
        <section className="studio-card p-5 space-y-3.5 lg:col-span-2">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">
              Skill của bạn (Chạy nhanh)
            </h2>
            <Link
              to="/skills"
              className="text-[12.5px] font-semibold text-[var(--studio-muted)] hover:text-[var(--studio-accent)] transition-colors"
            >
              Quản lý Skill
            </Link>
          </div>

          <div className="space-y-2.5">
            {ownedSkills.map((s) => (
              <div
                key={s.id}
                className="flex flex-wrap sm:flex-nowrap items-center justify-between gap-3 p-3 rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/40 hover:border-[var(--studio-accent-border)] transition-colors"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <img
                    src={s.thumbStudio}
                    alt={s.name}
                    className="w-16 h-11 rounded-lg object-cover border border-[var(--studio-border)] shrink-0 bg-[var(--studio-surface-2)]"
                  />
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-[14px] text-[var(--studio-title)] truncate">
                        {s.name}
                      </span>
                      <span className="px-2 py-0.5 rounded-md bg-[var(--studio-surface)] border border-[var(--studio-border)] text-[11px] font-medium text-[var(--studio-muted)]">
                        {s.format} · {s.durationLabel}
                      </span>
                    </div>
                    <p className="text-[12px] text-[var(--studio-muted)] mt-0.5">
                      {s.costNote}
                    </p>
                  </div>
                </div>
                <Link
                  to={s.studioRoute}
                  className="studio-btn-secondary inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[12.5px] font-semibold shrink-0"
                >
                  <Play className="w-3.5 h-3.5 text-[var(--studio-accent)]" />
                  Chạy Skill
                </Link>
              </div>
            ))}
          </div>

          <Link
            to="/skills"
            className="flex items-center justify-center gap-1.5 w-full py-2.5 rounded-xl border border-dashed border-[var(--studio-border-strong)] text-[12.5px] font-semibold text-[var(--studio-muted)] hover:text-[var(--studio-accent)] hover:border-[var(--studio-accent-border)] transition-colors"
          >
            <PlusCircle className="w-4 h-4" />
            Khám phá thêm Skill trong Cửa hàng Skill
          </Link>
        </section>

        {/* Right 1/3: Việc cần làm ngay */}
        <section className="studio-card p-5 space-y-3.5 flex flex-col">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">
              Việc cần làm ngay
            </h2>
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[var(--studio-accent-soft)] text-[var(--studio-accent)]">
              {actions.length} ưu tiên
            </span>
          </div>

          {actions.length === 0 ? (
            <div className="flex-1 grid place-items-center text-center py-6 text-[13px] text-[var(--studio-muted)] space-y-2">
              <div>
                <CheckCircle2 className="w-7 h-7 text-[var(--studio-success)] mx-auto mb-2" />
                <div>Không có việc tồn đọng.</div>
                <Link to="/new" className="text-[var(--studio-accent)] font-semibold hover:underline mt-1 inline-block">
                  Bắt đầu tạo video mới →
                </Link>
              </div>
            </div>
          ) : (
            <div className="divide-y divide-[var(--studio-border)] flex-1">
              {actions.slice(0, 4).map((act, idx) => (
                <div key={act.id} className="py-3 first:pt-0 last:pb-0 flex items-center justify-between gap-2.5">
                  <div className="flex items-start gap-2.5 min-w-0">
                    <span
                      className={`w-2 h-2 rounded-full mt-1.5 shrink-0 ${
                        idx === 0 ? "bg-[var(--studio-danger)]" : idx === 1 ? "bg-[var(--studio-warning)]" : "bg-[var(--studio-success)]"
                      }`}
                    />
                    <div className="min-w-0">
                      <div className="text-[13px] font-semibold text-[var(--studio-title)] leading-snug">
                        {act.title}
                      </div>
                      {act.detail && (
                        <div className="text-[11.5px] text-[var(--studio-muted)] mt-0.5 line-clamp-1">
                          {act.detail}
                        </div>
                      )}
                    </div>
                  </div>
                  <Link
                    to={act.to}
                    className="studio-btn-secondary px-2.5 py-1.5 rounded-lg text-[12px] font-semibold shrink-0"
                  >
                    {act.cta_label}
                  </Link>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Bottom Table: Video cập nhật gần đây */}
      <section className="studio-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">
            Video cập nhật gần đây
          </h2>
          <Link
            to="/videos?filter=all"
            className="inline-flex items-center gap-1 text-[13px] font-semibold text-[var(--studio-muted)] hover:text-[var(--studio-title)] transition-colors"
          >
            Xem tất cả
            <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.9} />
          </Link>
        </div>

        {recentRows.length === 0 ? (
          <div className="py-8 text-center text-[13.5px] text-[var(--studio-muted)]">
            Chưa có video nào. Hãy nhấn <strong>Tạo video mới</strong> để bắt đầu.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[var(--studio-border)] text-[11.5px] font-semibold text-[var(--studio-muted)]">
                  <th className="py-2.5 pr-3">Video</th>
                  <th className="py-2.5 px-3">Kênh đích</th>
                  <th className="py-2.5 px-3">Trạng thái</th>
                  <th className="py-2.5 px-3">Thời lượng / Lịch</th>
                  <th className="py-2.5 pl-3 text-right">Thao tác</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--studio-border)] text-[13px]">
                {recentRows.map((row) => (
                  <tr key={row.key} className="hover:bg-[var(--studio-surface-2)]/50 transition-colors">
                    <td className="py-3 pr-3">
                      <div className="flex items-center gap-3 min-w-[240px]">
                        {row.thumb ? (
                          <img
                            src={row.thumb}
                            alt=""
                            className="w-12 h-8 rounded-lg object-cover border border-[var(--studio-border)] shrink-0 bg-[var(--studio-surface-2)]"
                          />
                        ) : (
                          <div className="w-12 h-8 rounded-lg bg-[var(--studio-surface-2)] border border-[var(--studio-border)] grid place-items-center shrink-0">
                            <Film className="w-4 h-4 text-[var(--studio-muted)]" />
                          </div>
                        )}
                        <div className="min-w-0">
                          <Link
                            to={row.to}
                            className="font-semibold text-[var(--studio-title)] hover:text-[var(--studio-accent)] line-clamp-1"
                          >
                            {row.title}
                          </Link>
                          <div className="text-[11.5px] text-[var(--studio-muted)]">{row.skillLabel}</div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-3 text-[var(--studio-text)] whitespace-nowrap">{row.channel}</td>
                    <td className="py-3 px-3 whitespace-nowrap">
                      <span className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[11.5px] font-semibold ${toneClass[row.statusTone]}`}>
                        <span className="w-1.5 h-1.5 rounded-full bg-current" />
                        {row.statusLabel}
                      </span>
                    </td>
                    <td className="py-3 px-3 text-[var(--studio-muted)] whitespace-nowrap tabular-nums">
                      {row.timeText}
                    </td>
                    <td className="py-3 pl-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-3 font-semibold text-[12.5px]">
                        <Link to={row.to} className="text-[var(--studio-title)] hover:text-[var(--studio-accent)]">
                          Mở
                        </Link>
                        {row.ytUrl && (
                          <a
                            href={row.ytUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="text-[var(--studio-muted)] hover:text-[var(--studio-accent)] inline-flex items-center gap-0.5"
                          >
                            YouTube <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
