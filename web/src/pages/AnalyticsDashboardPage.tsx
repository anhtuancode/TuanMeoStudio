import { lazy, Suspense, useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  Film,
  FolderKanban,
  Link2,
  Plus,
} from "lucide-react";
import type { ProjectSummary, RetentionSummary } from "../types";
import { api } from "../api";
import { YouTubeStatus, vnTime } from "../components/YouTubeStatus";
import { formatDurationClock } from "../lib/viLabels";
import { getStyleDisplayMeta } from "../lib/styleMeta";

const RetentionPanel = lazy(() => import("../components/RetentionPanel"));

export default function AnalyticsDashboardPage() {
  const [params] = useSearchParams();
  const reportId = params.get("retention");
  const retention = useQuery({ queryKey: ["retention-list"], queryFn: api.listRetention });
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

  const ov = overviewQ.data;
  const channels = ov?.channels ?? [];
  const activeChannel = channels.find((c) => c.id === ov?.selected_channel_id) ?? channels[0];
  const funnel = ov?.funnel;
  const actions = ov?.actions_today ?? [];
  const uploadedSchedules = (schedulesQ.data?.schedules ?? [])
    .filter((s) => s.status === "UPLOADED" && s.youtube_video_id)
    .slice(0, 12);

  const projectBySlug = useMemo(() => {
    const map = new Map<string, ProjectSummary>();
    for (const p of projectsQ.data?.projects ?? []) {
      map.set(p.slug, p);
    }
    return map;
  }, [projectsQ.data]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
            Tổng quan xưởng
          </h1>
          <p className="text-[14px] text-[var(--studio-muted)] mt-1">
            Theo dõi tiến độ dựng video và lịch đăng YouTube hằng ngày
          </p>
        </div>
        <Link
          to="/new"
          className="studio-btn-primary inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-[13.5px] font-semibold"
        >
          <Plus className="w-4 h-4" strokeWidth={2.2} />
          Tạo video mới
        </Link>
      </div>

      {!activeChannel && !overviewQ.isLoading && (
        <div className="rounded-2xl border border-dashed border-[var(--studio-border-strong)] bg-[var(--studio-surface)] p-8 text-center space-y-3">
          <div className="text-[15px] font-bold text-[var(--studio-title)]">Chưa kết nối kênh YouTube</div>
          <p className="text-[13px] text-[var(--studio-muted)]">
            Kết nối kênh để đăng video lên YouTube và theo dõi lịch phát tự động.
          </p>
          <Link
            to="/settings"
            className="studio-btn-secondary inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-[13px] font-semibold"
          >
            <Link2 className="w-3.5 h-3.5 text-[var(--studio-accent)]" strokeWidth={1.85} />
            Mở Cài đặt kết nối
          </Link>
        </div>
      )}

      {/* 4 Operational KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Dự án đang làm</span>
            <FolderKanban className="w-4 h-4 text-[var(--studio-muted)]" strokeWidth={1.75} />
          </div>
          <div className="text-[28px] leading-none font-bold text-[var(--studio-title)] tabular-nums">
            {funnel?.total_active ?? 0}
          </div>
          <div className="text-[13px] text-[var(--studio-muted)]">
            {funnel?.ready_unpublished ?? 0} video sẵn sàng đăng
          </div>
        </div>

        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Đã đăng YouTube</span>
            <CheckCircle2 className="w-4 h-4 text-[var(--studio-success)]" strokeWidth={1.85} />
          </div>
          <div className="text-[28px] leading-none font-bold text-[var(--studio-success)] tabular-nums">
            {ov?.channel_health?.tracked_videos ?? 0}
          </div>
          <div className="text-[13px] text-[var(--studio-muted)]">
            {funnel?.public ?? 0} công khai · {funnel?.private_draft ?? 0} riêng tư
          </div>
        </div>

        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Đã hẹn giờ</span>
            <CalendarClock className="w-4 h-4 text-[var(--studio-info)]" strokeWidth={1.85} />
          </div>
          <div className="text-[28px] leading-none font-bold text-[var(--studio-title)] tabular-nums">
            {funnel?.scheduled ?? 0}
          </div>
          <div className="text-[13px] text-[var(--studio-info)] truncate">
            {activeChannel?.title ?? "Chưa kết nối kênh"}
          </div>
        </div>

        <div className="studio-card p-5 space-y-2">
          <div className="flex items-center justify-between text-[13px] font-medium text-[var(--studio-muted)]">
            <span>Cần xem lại</span>
            <AlertTriangle className="w-4 h-4 text-[var(--studio-accent)]" strokeWidth={1.85} />
          </div>
          <div className="text-[28px] leading-none font-bold text-[var(--studio-accent)] tabular-nums">
            {funnel?.failed_schedules ?? 0}
          </div>
          <div className="text-[13px] text-[var(--studio-muted)]">
            {(funnel?.failed_schedules ?? 0) === 0 ? "Tất cả đều ổn định" : "Cần kiểm tra lại"}
          </div>
        </div>
      </div>

      {/* Action Center — Việc cần làm hôm nay */}
      {actions.length > 0 && (
        <div className="studio-card p-5 space-y-3">
          <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">Việc cần làm hôm nay</h2>
          <div className="divide-y divide-[var(--studio-border)]">
            {actions.map((act, idx) => (
              <div key={act.id} className="py-3.5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-3 min-w-0">
                  <span
                    className={`w-2 h-2 rounded-full mt-2 shrink-0 ${
                      idx === 0 ? "bg-[var(--studio-warning)]" : "bg-[var(--studio-success)]"
                    }`}
                    aria-hidden="true"
                  />
                  <div className="min-w-0">
                    <div className="text-[14px] font-semibold text-[var(--studio-title)]">{act.title}</div>
                    <div className="text-[13px] text-[var(--studio-muted)] mt-0.5">{act.detail}</div>
                  </div>
                </div>
                <Link
                  to={act.to}
                  className="studio-btn-secondary inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[13px] font-semibold shrink-0"
                >
                  <span>{act.cta_label}</span>
                  <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.85} />
                </Link>
              </div>
            ))}
          </div>
        </div>
      )}

      {reportId && (
        <Suspense fallback={<p className="text-sm text-[var(--studio-muted)]">Đang tải báo cáo giữ chân…</p>}>
          <RetentionPanel key={reportId} id={reportId} />
        </Suspense>
      )}

      {/* Recent Uploads — Video gần đây */}
      <div className="studio-card p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">
            Video gần đây ({uploadedSchedules.length})
          </h2>
          <Link
            to="/youtube"
            className="inline-flex items-center gap-1 text-[13px] font-semibold text-[var(--studio-muted)] hover:text-[var(--studio-title)] transition-colors"
          >
            Xem tất cả
            <ArrowRight className="w-3.5 h-3.5" strokeWidth={1.85} />
          </Link>
        </div>

        {retention.error && (
          <p className="text-[13px] text-[var(--studio-danger)]" role="alert">
            {retention.error.message}
          </p>
        )}
        <RetentionComparison reports={retention.data ?? []} channels={channels} />

        {uploadedSchedules.length === 0 ? (
          <div className="text-[13px] text-[var(--studio-muted)] py-10 text-center rounded-xl bg-[var(--studio-surface-2)]/50 border border-dashed border-[var(--studio-border-strong)]">
            Chưa có video nào được đăng lên YouTube.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13px] text-left">
              <thead>
                <tr className="border-b border-[var(--studio-border)] text-[var(--studio-muted)]">
                  <th className="py-2.5 pr-4 font-medium">Video</th>
                  <th className="py-2.5 px-3 font-medium">Trạng thái</th>
                  <th className="py-2.5 px-3 font-medium">Thời gian đăng</th>
                  <th className="py-2.5 pl-3 font-medium text-right">Thao tác nhanh</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--studio-border)]">
                {uploadedSchedules.map((s) => {
                  const proj = projectBySlug.get(s.project_slug);
                  const styleMeta = getStyleDisplayMeta(proj?.style_ref);
                  const pubInfo = ov?.project_publish_map?.[s.project_slug];
                  const durLabel = formatDurationClock(pubInfo?.duration_s);

                  return (
                    <tr
                      key={s.id}
                      className="hover:bg-[var(--studio-surface-2)]/50 transition-colors"
                    >
                      <td className="py-3 pr-4 max-w-[380px]">
                        <div className="flex items-center gap-3 min-w-0">
                          <div className="w-11 h-14 rounded-lg bg-[var(--studio-surface-2)] border border-[var(--studio-border)] overflow-hidden shrink-0 grid place-items-center">
                            {proj?.thumbnail_url ? (
                              <img
                                src={proj.thumbnail_url}
                                alt={s.title}
                                className="w-full h-full object-cover"
                              />
                            ) : (
                              <Film className="w-4 h-4 text-[var(--studio-muted)]" strokeWidth={1.75} />
                            )}
                          </div>
                          <div className="min-w-0">
                            <div className="font-semibold text-[14px] text-[var(--studio-title)] truncate">
                              {s.title}
                            </div>
                            <div className="text-[12.5px] text-[var(--studio-muted)] mt-0.5 truncate">
                              {styleMeta.title}
                              {durLabel ? ` · ${durLabel}` : ""}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="py-3 px-3">
                        <YouTubeStatus video={s} />
                      </td>
                      <td className="py-3 px-3 text-[var(--studio-muted)] whitespace-nowrap">
                        {vnTime(s.created_at)}
                      </td>
                      <td className="py-3 pl-3 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/projects/${encodeURIComponent(s.project_slug)}?step=publish&channel=${encodeURIComponent(s.channel_id)}`}
                            className="studio-btn-secondary px-3 py-1.5 rounded-lg text-[12.5px] font-semibold"
                          >
                            Mở
                          </Link>
                          <a
                            href={`https://studio.youtube.com/video/${s.youtube_video_id}/analytics`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="studio-btn-secondary inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-[12.5px] font-semibold"
                          >
                            <span>Thống kê</span>
                            <ExternalLink className="w-3 h-3" strokeWidth={1.75} />
                          </a>
                          <Link
                            to={`/?retention=${encodeURIComponent(s.id)}`}
                            className="px-2 py-1.5 text-[12.5px] font-medium text-[var(--studio-muted)] hover:text-[var(--studio-accent)] transition-colors"
                          >
                            Giữ chân
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

function RetentionComparison({
  reports,
  channels,
}: {
  reports: RetentionSummary[];
  channels: { id: string; title: string }[];
}) {
  if (!reports.length) return null;
  const groups = [
    { label: "Kênh", key: (r: RetentionSummary) => channels.find((c) => c.id === r.channel_id)?.title || r.channel_id },
    { label: "Phong cách", key: (r: RetentionSummary) => r.style },
    { label: "Chủ đề", key: (r: RetentionSummary) => r.topic },
    { label: "Mở đầu", key: (r: RetentionSummary) => r.features?.hook_type },
    { label: "Giọng đọc", key: (r: RetentionSummary) => [r.features?.voice, r.features?.voice_rate].filter(Boolean).join(" ") },
    { label: "Kiểu dựng", key: (r: RetentionSummary) => r.features?.edit_style },
  ];
  return (
    <details className="rounded-xl bg-[var(--studio-surface-2)]/70 border border-[var(--studio-border)] p-3.5 text-[13px] text-[var(--studio-text)]">
      <summary className="cursor-pointer font-semibold text-[var(--studio-title)]">
        So sánh tỷ lệ giữ chân trung bình ({reports.length} video)
      </summary>
      <div className="grid gap-4 mt-3 lg:grid-cols-3">
        {groups.map((group) => {
          const buckets = new Map<string, RetentionSummary[]>();
          for (const report of reports) {
            const name = group.key(report) || "Chưa phân loại";
            const bucket = buckets.get(name) ?? [];
            bucket.push(report);
            buckets.set(name, bucket);
          }
          return (
            <table key={group.label} className="w-full text-left text-[12.5px]">
              <thead>
                <tr className="text-[var(--studio-muted)]">
                  <th className="pb-1.5 font-medium">{group.label}</th>
                  <th className="pb-1.5 font-medium">3 giây</th>
                  <th className="pb-1.5 font-medium">Cuối</th>
                </tr>
              </thead>
              <tbody>
                {Array.from(buckets, ([name, rows]) => (
                  <tr key={name} className="border-t border-[var(--studio-border)]">
                    <td className="py-1.5">
                      {name} ({rows.length})
                    </td>
                    <td>{(rows.reduce((sum, r) => sum + r.hook_retention_3s, 0) / rows.length).toFixed(1)}%</td>
                    <td>{(rows.reduce((sum, r) => sum + r.end_pct, 0) / rows.length).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          );
        })}
      </div>
    </details>
  );
}
