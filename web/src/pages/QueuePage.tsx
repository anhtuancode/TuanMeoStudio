import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  Film,
  RefreshCw,
  RotateCcw,
  Square,
  Trash2,
} from "lucide-react";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { StatusBadge, type BadgeTone } from "../components/StatusBadge";
import type { JobEvent, JobRecord } from "../types";

function jobStatusMeta(status: string): {
  tone: BadgeTone;
  label: string;
  barClass: string;
  trackClass: string;
  pctClass: string;
} {
  switch (status) {
    case "RUNNING":
      return {
        tone: "info",
        label: "Đang xử lý",
        barClass: "bg-[#4F46E5]",
        trackClass: "bg-[#EEF2FF]",
        pctClass: "text-[#4F46E5]",
      };
    case "QUEUED":
      return {
        tone: "warning",
        label: "Trong hàng đợi",
        barClass: "bg-[#F59E0B]",
        trackClass: "bg-[#FEF3C7]",
        pctClass: "text-[#B45309]",
      };
    case "COMPLETED":
    case "SUCCEEDED":
      return {
        tone: "success",
        label: "Hoàn tất",
        barClass: "bg-[#15803D]",
        trackClass: "bg-[#DCFCE7]",
        pctClass: "text-[#15803D]",
      };
    case "FAILED":
    case "INTERRUPTED":
      return {
        tone: "danger",
        label: "Cần xử lý",
        barClass: "bg-[#DC2626]",
        trackClass: "bg-[#FEE2E2]",
        pctClass: "text-[#B91C1C]",
      };
    case "CANCELLED":
      return {
        tone: "neutral",
        label: "Đã hủy",
        barClass: "bg-[#94A3B8]",
        trackClass: "bg-[#F1F5F9]",
        pctClass: "text-[#64748B]",
      };
    default:
      return {
        tone: "neutral",
        label: "Đang chờ",
        barClass: "bg-[#64748B]",
        trackClass: "bg-[#F1F5F9]",
        pctClass: "text-[#64748B]",
      };
  }
}

function describeJob(job: JobRecord, projectTitle?: string): string {
  const name = projectTitle || job.project_slug || "Nhiều video";
  switch (job.stage) {
    case "image":
      return job.kind === "batch_images" ? "Tạo ảnh hàng loạt" : `Tạo ảnh minh họa — ${name}`;
    case "render":
      return job.kind === "batch_render" ? "Xuất video hàng loạt" : `Dựng video hoàn chỉnh — ${name}`;
    case "localize":
      return `Chuẩn hóa kịch bản tiếng Việt — ${name}`;
    case "seo":
      return `Viết tiêu đề & mô tả AI — ${name}`;
    case "publish":
      return `Đăng video lên YouTube — ${name}`;
    case "qa":
      return `Kiểm tra chất lượng — ${name}`;
    case "analyze":
      return "Phân tích phong cách từ video mẫu";
    case "generate":
      return `Tạo kịch bản mới — ${name}`;
    case "analytics_sync":
      return "Đồng bộ số liệu YouTube";
    default:
      return name;
  }
}

function formatFriendlyTime(iso?: string | null): string {
  if (!iso) return "";
  try {
    const d = new Date(iso);
    return d.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
  } catch {
    return "";
  }
}

export default function QueuePage({ liveLogs }: { liveLogs: JobEvent[] }) {
  const qc = useQueryClient();
  const [notice, setNotice] = useState<string | null>(null);

  const jobsQ = useQuery({ queryKey: ["jobs"], queryFn: api.listJobs, refetchInterval: 3000 });
  const projectsQ = useQuery({ queryKey: ["projects"], queryFn: api.listProjects });

  const projectMap = useMemo(
    () => new Map((projectsQ.data?.projects ?? []).map((p) => [p.slug, p])),
    [projectsQ.data?.projects]
  );

  const cancelMut = useMutation({
    mutationFn: (id: string) => api.cancelJob(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["jobs"] }),
  });

  const resumeMut = useMutation({
    mutationFn: (id: string) => api.resumeJob(id),
    onSuccess: () => {
      setNotice("Đã xếp hàng thử lại tác vụ.");
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const clearMut = useMutation({
    mutationFn: () => api.deleteCompletedJobs(),
    onSuccess: (res) => {
      setNotice(`Đã dọn sạch ${res.deleted} tác vụ đã kết thúc.`);
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err) => setNotice(`Chưa dọn được lịch sử: ${(err as Error).message}`),
  });

  const jobs = jobsQ.data?.jobs ?? [];

  const counts = useMemo(() => {
    let running = 0;
    let failed = 0;
    let completed = 0;
    let queued = 0;
    for (const j of jobs) {
      if (j.status === "RUNNING") running += 1;
      else if (j.status === "FAILED" || j.status === "INTERRUPTED") failed += 1;
      else if (j.status === "COMPLETED" || j.status === "SUCCEEDED") completed += 1;
      else if (j.status === "QUEUED") queued += 1;
    }
    return { running, failed, completed, queued };
  }, [jobs]);

  const finishedCount = jobs.filter((j) =>
    ["COMPLETED", "SUCCEEDED", "FAILED", "CANCELLED", "INTERRUPTED"].includes(j.status)
  ).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#0F172A]">Tiến trình chạy</h1>
          <p className="text-sm text-[#64748B] mt-1">
            Theo dõi trực tiếp quá trình tạo ảnh, lồng tiếng và ghép video hoàn chỉnh
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={finishedCount === 0 || clearMut.isPending}
            onClick={() => clearMut.mutate()}
            className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] disabled:opacity-50 text-xs font-semibold text-[#334155]"
          >
            <Trash2 className="w-3.5 h-3.5" strokeWidth={1.75} />
            Dọn tác vụ đã xong
          </button>
          <button
            type="button"
            onClick={() => qc.invalidateQueries({ queryKey: ["jobs"] })}
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-semibold text-white"
          >
            <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} />
            Làm mới
          </button>
        </div>
      </div>

      {/* 4 KPI Summary Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="text-xs font-semibold text-[#64748B]">Đang xử lý</div>
          <div className="text-[32px] font-bold text-[#4F46E5] mt-1">{counts.running}</div>
          <div className="text-xs text-[#64748B] mt-0.5">Đang tạo giọng đọc &amp; ghép hình</div>
        </div>
        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="text-xs font-semibold text-[#64748B]">Cần xử lý</div>
          <div className="text-[32px] font-bold text-[#B91C1C] mt-1">{counts.failed}</div>
          <div className="text-xs text-[#64748B] mt-0.5">Bấm thử lại để tiếp tục</div>
        </div>
        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="text-xs font-semibold text-[#64748B]">Hoàn tất</div>
          <div className="text-[32px] font-bold text-[#15803D] mt-1">{counts.completed}</div>
          <div className="text-xs text-[#64748B] mt-0.5">Sẵn sàng kiểm tra &amp; đăng</div>
        </div>
        <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <div className="text-xs font-semibold text-[#64748B]">Trong hàng đợi</div>
          <div className="text-[32px] font-bold text-[#0F172A] mt-1">{counts.queued}</div>
          <div className="text-xs text-[#64748B] mt-0.5">Tự động chạy kế tiếp</div>
        </div>
      </div>

      {notice && (
        <div
          role="status"
          aria-live="polite"
          className="px-4 py-3 rounded-xl bg-[#EEF2FF] border border-[#C7D2FE] text-sm font-medium text-[#4F46E5]"
        >
          {notice}
        </div>
      )}

      {/* Job Cards */}
      <div className="space-y-3.5">
        {jobs.map((job) => {
          const meta = jobStatusMeta(job.status);
          const proj = job.project_slug ? projectMap.get(job.project_slug) : undefined;
          const isFailed = job.status === "FAILED" || job.status === "INTERRUPTED";
          const isDone = job.status === "COMPLETED" || job.status === "SUCCEEDED";
          const progressValue = isDone ? 100 : Math.max(0, Math.min(100, job.progress_pct || 0));

          const friendlyMessage = isFailed
            ? job.user_message_vi || "Tác vụ bị gián đoạn. Bạn có thể bấm thử lại hoặc mở chi tiết kỹ thuật."
            : isDone
              ? `Hoàn thành lúc ${formatFriendlyTime(job.finished_at || job.created_at) || "vừa xong"}`
              : job.status === "RUNNING"
                ? `Bước hiện tại: đang xử lý (${progressValue}%)`
                : job.status === "QUEUED"
                  ? "Đang chờ máy tính hoàn tất tác vụ trước đó"
                  : "Đã dừng tác vụ theo yêu cầu";

          return (
            <div key={job.id} className="rounded-2xl border border-[#E2E8F0] bg-white p-5 space-y-3.5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex items-start gap-3.5 min-w-0 flex-1">
                  {proj?.thumbnail_url ? (
                    <img
                      src={proj.thumbnail_url}
                      alt={proj.title}
                      className="w-12 h-12 rounded-xl object-cover border border-[#E2E8F0] shrink-0"
                    />
                  ) : (
                    <div className="w-12 h-12 rounded-xl bg-[#F1F5F9] text-[#64748B] flex items-center justify-center shrink-0">
                      {isDone ? (
                        <CheckCircle2 className="w-5 h-5 text-[#15803D]" strokeWidth={1.75} />
                      ) : (
                        <Film className="w-5 h-5" strokeWidth={1.75} />
                      )}
                    </div>
                  )}

                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-sm text-[#0F172A] truncate">
                        {describeJob(job, proj?.title)}
                      </span>
                      <StatusBadge tone={meta.tone} label={meta.label} />
                    </div>
                    <p
                      className={`text-xs leading-relaxed ${
                        isFailed ? "text-[#B91C1C] font-medium" : "text-[#64748B]"
                      }`}
                    >
                      {friendlyMessage}
                    </p>
                    {isFailed && job.suggested_action && (
                      <p className="text-xs text-[#B45309] bg-[#FEF3C7] inline-block px-2.5 py-1 rounded-lg">
                        Gợi ý: {job.suggested_action}
                      </p>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-2.5 shrink-0">
                  <span className={`text-sm font-bold tabular-nums ${meta.pctClass}`}>
                    {progressValue}%
                  </span>

                  {(job.status === "QUEUED" || job.status === "RUNNING") && (
                    <button
                      type="button"
                      onClick={() => cancelMut.mutate(job.id)}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#FEE2E2] hover:border-[#FECACA] hover:text-[#B91C1C] text-xs font-semibold text-[#334155]"
                    >
                      <Square className="w-3 h-3" strokeWidth={1.75} />
                      Tạm dừng
                    </button>
                  )}

                  {(isFailed || job.status === "CANCELLED") && (
                    <button
                      type="button"
                      onClick={() => resumeMut.mutate(job.id)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-semibold text-white"
                    >
                      <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.75} />
                      Thử lại bước này
                    </button>
                  )}

                  {isDone && job.project_slug && (
                    <Link
                      to={`/projects/${encodeURIComponent(job.project_slug)}`}
                      className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
                    >
                      Mở video
                    </Link>
                  )}
                </div>
              </div>

              {/* Status-colored progress bar (strictly red when FAILED) */}
              <div className={`w-full h-2 rounded-full overflow-hidden ${meta.trackClass}`}>
                <div
                  className={`h-full rounded-full transition-all duration-300 ${meta.barClass}`}
                  style={{ width: `${progressValue}%` }}
                />
              </div>

              {(job.error || job.logs) && (
                <Accordion title="Xem chi tiết kỹ thuật (dành cho hỗ trợ)">
                  <div className="space-y-2 pt-1">
                    {job.error && (
                      <div className="text-xs font-mono text-[#B91C1C] bg-[#FEE2E2]/50 rounded-lg p-2.5">
                        {job.error}
                      </div>
                    )}
                    {job.logs && (
                      <pre className="text-[11px] font-mono bg-[#F8FAFC] border border-[#E2E8F0] rounded-lg p-3 max-h-48 overflow-y-auto text-[#334155] whitespace-pre-wrap">
                        {job.logs}
                      </pre>
                    )}
                  </div>
                </Accordion>
              )}
            </div>
          );
        })}

        {jobs.length === 0 && (
          <div className="rounded-2xl border border-dashed border-[#CBD5E1] bg-white p-10 text-center text-sm text-[#64748B]">
            Hiện chưa có tác vụ nào đang chạy hoặc đã lưu.
          </div>
        )}
      </div>

      {/* Collapsed live stream logs */}
      <Accordion title="Luồng cập nhật trực tiếp từ máy tính">
        <div className="font-mono text-xs bg-[#F8FAFC] border border-[#E2E8F0] rounded-xl p-3.5 max-h-56 overflow-y-auto space-y-1">
          {liveLogs.length === 0 && (
            <div className="text-[#64748B]">Đang chờ cập nhật mới...</div>
          )}
          {liveLogs.map((ev, i) => (
            <div key={i} className="text-[#334155]">
              <span className="text-[#4F46E5] font-semibold">[{ev.job_id}]</span>{" "}
              <span className="text-[#64748B]">({ev.progress_pct}%)</span> {ev.log_line}
            </div>
          ))}
        </div>
      </Accordion>
    </div>
  );
}
