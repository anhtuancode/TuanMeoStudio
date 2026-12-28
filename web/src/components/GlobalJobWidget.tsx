import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Loader2,
  RotateCcw,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api";
import type { JobEvent, JobRecord } from "../types";
import { Accordion } from "./Accordion";
import { LoadingButton } from "./LoadingUI";
import { StatusBadge } from "./StatusBadge";

function describeJobTitle(job: JobRecord): string {
  if (job.kind === "full_auto" || job.stage === "full_auto") return "Tạo video tự động trọn gói";
  if (job.kind === "project_generate") return "Viết kịch bản video mới";
  if (job.kind === "batch_images") return "Tạo ảnh hàng loạt";
  if (job.kind === "batch_render") return "Dựng video hàng loạt";
  if (job.stage === "image") return "Tạo hình ảnh minh họa";
  if (job.stage === "render") return "Dựng video MP4";
  if (job.stage === "publish") return "Tải video lên YouTube";
  if (job.stage === "seo") return "Viết mô tả YouTube";
  if (job.stage === "qa") return "Kiểm tra chất lượng video";
  if (job.stage === "i2v") return "Chuẩn bị chuyển động";
  return "Đang xử lý tác vụ";
}

function isRunning(status: string): boolean {
  return status === "RUNNING" || status === "QUEUED" || status === "PENDING";
}

function isCompleted(status: string): boolean {
  return status === "COMPLETED" || status === "SUCCEEDED";
}

function isFailed(status: string): boolean {
  return status === "FAILED" || status === "INTERRUPTED";
}

export function GlobalJobWidget({
  liveLogs,
  dockMode = false,
}: {
  liveLogs: JobEvent[];
  dockMode?: boolean;
}) {
  const location = useLocation();
  const qc = useQueryClient();
  const [open, setOpen] = useState(false);
  const [busyJobId, setBusyJobId] = useState<string | null>(null);

  const jobsQ = useQuery({
    queryKey: ["jobs"],
    queryFn: api.listJobs,
    refetchInterval: 4000,
  });

  useEffect(() => {
    if (liveLogs.length > 0) {
      const latest = liveLogs[0];
      if (isCompleted(latest.status) || isFailed(latest.status)) {
        qc.invalidateQueries({ queryKey: ["projects"] });
        qc.invalidateQueries({ queryKey: ["schedules"] });
      }
      qc.invalidateQueries({ queryKey: ["jobs"] });
    }
  }, [liveLogs, qc]);

  const cancelMut = useMutation({
    mutationFn: (id: string) => api.cancelJob(id),
    onMutate: (id) => setBusyJobId(id),
    onSettled: () => {
      setBusyJobId(null);
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const retryMut = useMutation({
    mutationFn: (id: string) => api.resumeJob(id),
    onMutate: (id) => setBusyJobId(id),
    onSettled: () => {
      setBusyJobId(null);
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
  });

  const clearMut = useMutation({
    mutationFn: () => api.deleteCompletedJobs(),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["jobs"] }),
  });

  const jobs = jobsQ.data?.jobs ?? [];
  const activeJobs = jobs.filter((j) => isRunning(j.status));
  const failedCount = jobs.filter((j) => isFailed(j.status)).length;
  const finishedCount = jobs.filter((j) => !isRunning(j.status)).length;
  const primaryActive = activeJobs[0];

  const onProjectPage = location.pathname.startsWith("/projects/");
  const hideFloatingCard = onProjectPage && primaryActive?.stage === "render";

  return (
    <>
      {/* Floating bottom-right widget (hidden during active MP4 render on project page to prevent duplicate progress & button overlap) */}
      {!hideFloatingCard && (
        <div className={`fixed right-5 z-30 ${dockMode ? "bottom-24 sm:bottom-5" : "bottom-5"}`}>
          {primaryActive ? (
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="w-72 rounded-2xl bg-[var(--studio-surface)] border border-[var(--studio-accent-border)] shadow-xl p-3.5 text-left hover:border-[var(--studio-accent)] transition-colors space-y-2 cursor-pointer"
            >
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2 min-w-0">
                  <Loader2 className="w-4 h-4 text-[var(--studio-accent)] motion-safe:animate-spin shrink-0" strokeWidth={2} />
                  <span className="text-[13px] font-semibold text-[var(--studio-title)] truncate">
                    {describeJobTitle(primaryActive)}...
                  </span>
                </div>
                <span className="text-xs font-bold text-[var(--studio-accent)] tabular-nums shrink-0">
                  {primaryActive.progress_pct}%
                </span>
              </div>
              <div className="w-full h-1.5 rounded-full bg-[var(--studio-surface-2)] overflow-hidden">
                <div
                  className="h-full rounded-full bg-[var(--studio-accent)] transition-all duration-300"
                  style={{ width: `${Math.max(8, primaryActive.progress_pct)}%` }}
                />
              </div>
              {activeJobs.length > 1 && (
                <div className="text-[12px] text-[var(--studio-muted)]">
                  Và {activeJobs.length - 1} việc khác đang xếp hàng • Bấm để xem
                </div>
              )}
            </button>
          ) : (
            <button
              type="button"
              onClick={() => setOpen(true)}
              aria-label="Xem hoạt động gần đây"
              className="inline-flex items-center gap-2 px-3.5 py-2.5 rounded-full bg-[var(--studio-surface)] border border-[var(--studio-border-strong)] hover:border-[var(--studio-accent-border)] shadow-lg text-[13px] font-medium text-[var(--studio-text)] hover:text-[var(--studio-title)] transition-colors cursor-pointer"
            >
              <Activity className="w-4 h-4 text-[var(--studio-accent)]" strokeWidth={1.75} />
              <span>Hoạt động</span>
              {failedCount > 0 && (
                <span
                  className="w-2 h-2 rounded-full bg-[var(--studio-danger)]"
                  title={`Có ${failedCount} việc cần kiểm tra`}
                />
              )}
            </button>
          )}
        </div>
      )}

      {/* Slide-over Drawer */}
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <button
            type="button"
            aria-label="Đóng ngăn hoạt động"
            className="flex-1 bg-[#0F172A]/35 backdrop-blur-[1px]"
            onClick={() => setOpen(false)}
          />
          <aside className="w-full max-w-md bg-white border-l border-[#E2E8F0] shadow-2xl flex flex-col h-full">
            <div className="px-5 py-4 border-b border-[#E2E8F0] flex items-center justify-between gap-2">
              <div>
                <h2 className="font-bold text-base text-[#0F172A]">Hoạt động trên máy</h2>
                <p className="text-xs text-[#64748B] mt-0.5">
                  Theo dõi các tác vụ đang chạy và lịch sử gần đây
                </p>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Đóng"
                className="p-2 rounded-xl text-[#64748B] hover:bg-[#F1F5F9]"
              >
                <X className="w-4 h-4" strokeWidth={1.75} />
              </button>
            </div>

            {finishedCount > 0 && (
              <div className="px-5 py-2.5 border-b border-[#F1F5F9] flex justify-end">
                <LoadingButton
                  size="sm"
                  variant="secondary"
                  loading={clearMut.isPending}
                  loadingText="Đang dọn..."
                  icon={<Trash2 className="w-3.5 h-3.5" strokeWidth={1.75} />}
                  onClick={() => clearMut.mutate()}
                >
                  Xóa lịch sử đã xong ({finishedCount})
                </LoadingButton>
              </div>
            )}

            <div className="flex-1 overflow-y-auto p-4 space-y-3 bg-[#F8FAFC]">
              {jobs.length === 0 && (
                <div className="rounded-2xl border border-dashed border-[#CBD5E1] bg-white p-8 text-center text-xs text-[#64748B]">
                  Chưa có hoạt động nào gần đây.
                </div>
              )}

              {jobs.map((job) => {
                const running = isRunning(job.status);
                const failed = isFailed(job.status);
                const ok = isCompleted(job.status);
                const barColor = failed ? "bg-[#DC2626]" : ok ? "bg-[#15803D]" : "bg-[#4F46E5]";
                const badge = running
                  ? { tone: "info" as const, label: "Đang chạy" }
                  : ok
                    ? { tone: "success" as const, label: "Hoàn tất" }
                    : failed
                      ? { tone: "danger" as const, label: "Cần sửa" }
                      : { tone: "neutral" as const, label: "Đã dừng" };

                return (
                  <div
                    key={job.id}
                    className={`rounded-2xl bg-white border p-4 space-y-2.5 ${
                      failed ? "border-[#FECACA]" : "border-[#E2E8F0]"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2 min-w-0">
                        {running && (
                          <Loader2
                            className="w-4 h-4 text-[#4F46E5] motion-safe:animate-spin shrink-0 mt-0.5"
                            strokeWidth={2}
                          />
                        )}
                        {ok && (
                          <CheckCircle2
                            className="w-4 h-4 text-[#15803D] shrink-0 mt-0.5"
                            strokeWidth={2}
                          />
                        )}
                        {failed && (
                          <AlertCircle
                            className="w-4 h-4 text-[#DC2626] shrink-0 mt-0.5"
                            strokeWidth={2}
                          />
                        )}
                        <div className="min-w-0">
                          <div className="text-xs font-bold text-[#0F172A] leading-snug">
                            {describeJobTitle(job)}
                          </div>
                          <div className="text-[11px] text-[#64748B] mt-0.5">
                            {new Date(job.created_at).toLocaleString("vi-VN", {
                              timeZone: "Asia/Ho_Chi_Minh",
                              hour: "2-digit",
                              minute: "2-digit",
                              day: "2-digit",
                              month: "2-digit",
                            })}
                          </div>
                        </div>
                      </div>
                      <StatusBadge tone={badge.tone} label={badge.label} />
                    </div>

                    <div className="space-y-1">
                      <div className="w-full h-2 rounded-full bg-[#F1F5F9] overflow-hidden">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${barColor}`}
                          style={{ width: `${failed ? Math.max(20, job.progress_pct || 100) : ok ? 100 : Math.max(8, job.progress_pct)}%` }}
                        />
                      </div>
                      {running && (
                        <div className="text-right text-[11px] font-semibold text-[#4F46E5] tabular-nums">
                          {job.progress_pct}%
                        </div>
                      )}
                    </div>

                    {failed && (job.user_message_vi || job.error) && (
                      <div className="rounded-xl bg-[#FEE2E2]/80 border border-[#FECACA] px-3 py-2 text-[11px] text-[#991B1B] space-y-1">
                        <div className="font-semibold">
                          {job.user_message_vi || "Đã xảy ra sự cố khi xử lý tác vụ này."}
                        </div>
                        {job.suggested_action && <div>Gợi ý: {job.suggested_action}</div>}
                      </div>
                    )}

                    <div className="flex items-center justify-end gap-2">
                      {running && (
                        <LoadingButton
                          size="sm"
                          variant="danger"
                          loading={busyJobId === job.id && cancelMut.isPending}
                          loadingText="Đang hủy..."
                          icon={<Square className="w-3 h-3" strokeWidth={2} />}
                          onClick={() => cancelMut.mutate(job.id)}
                        >
                          Hủy
                        </LoadingButton>
                      )}
                      {failed && (
                        <LoadingButton
                          size="sm"
                          variant="soft"
                          loading={busyJobId === job.id && retryMut.isPending}
                          loadingText="Đang chạy lại..."
                          icon={<RotateCcw className="w-3 h-3" strokeWidth={2} />}
                          onClick={() => retryMut.mutate(job.id)}
                        >
                          Thử lại
                        </LoadingButton>
                      )}
                    </div>

                    {(job.logs || job.error) && (
                      <Accordion title="Xem chi tiết kỹ thuật">
                        <pre className="whitespace-pre-wrap break-words font-mono text-[10px] text-[#475569] max-h-36 overflow-y-auto">
                          {[job.error, job.logs].filter(Boolean).join("\n\n")}
                        </pre>
                      </Accordion>
                    )}
                  </div>
                );
              })}
            </div>
          </aside>
        </div>
      )}
    </>
  );
}
