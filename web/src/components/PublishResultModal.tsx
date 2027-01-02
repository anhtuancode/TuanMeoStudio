import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  Loader2,
  RotateCcw,
  X,
  XCircle,
} from "lucide-react";
import { api } from "../api";
import { Accordion } from "./Accordion";
import { YouTubeStatus } from "./YouTubeStatus";
import type { PublishSchedule } from "../types";

export interface PublishModalState {
  phase: "uploading" | "uploaded" | "duplicate" | "failed";
  needsReconciliation?: boolean;
  title: string;
  channelTitle: string;
  scheduleId?: string;
  jobId?: string;
  scheduledAt?: string | null;
  mode?: string;
  warning?: string | null;
  youtubeVideoId?: string | null;
  video?: PublishSchedule;
  progressPct?: number;
  userMessageVi?: string;
  suggestedAction?: string;
  technicalError?: string;
  logs?: string;
}

export function PublishResultModal({
  state,
  onChangeState,
  onClose,
  onRetry,
}: {
  state: PublishModalState | null;
  onChangeState: (next: PublishModalState) => void;
  onClose: () => void;
  onRetry?: (scheduleId: string) => void;
}) {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [retryBusy, setRetryBusy] = useState(false);

  const isUploading = state?.phase === "uploading";
  const jobId = state?.jobId;
  const scheduleId = state?.scheduleId;

  useEffect(() => {
    if (!isUploading || !jobId) return;

    let cancelled = false;
    let timer: number | undefined;
    let pollFailures = 0;

    const poll = async () => {
      try {
        const { job } = await api.getJob(jobId);
        if (cancelled) return;
        pollFailures = 0;

        const st = job.status;
        if (st === "QUEUED" || st === "RUNNING") {
          onChangeState({
            ...state,
            phase: "uploading",
            progressPct: Math.max(8, job.progress_pct || 0),
          });
          timer = window.setTimeout(poll, 1200);
          return;
        }

        qc.invalidateQueries({ queryKey: ["schedules"] });
        qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
        qc.invalidateQueries({ queryKey: ["youtube-channels"] });
        qc.invalidateQueries({ queryKey: ["jobs"] });

        const sched = scheduleId ? (await api.getSchedule(scheduleId)).schedule : undefined;
        if (cancelled) return;

        if (sched?.status === "SKIPPED_DUPLICATE") {
          onChangeState({
            ...state,
            phase: "duplicate",
            progressPct: 100,
            youtubeVideoId: sched.youtube_video_id || null,
            userMessageVi:
              "Video này đã từng được đăng trên kênh trước đó nên hệ thống đã tự động bỏ qua để tiết kiệm hạn mức YouTube.",
          });
          return;
        }

        if (sched?.status === "UPLOADED" && sched.youtube_video_id) {
          onChangeState({
            ...state,
            phase: "uploaded",
            progressPct: 100,
            mode: sched?.mode || state.mode,
            scheduledAt: sched?.scheduled_at ?? state.scheduledAt,
            youtubeVideoId: sched?.youtube_video_id || null,
            video: sched,
          });
          return;
        }

        onChangeState({
          ...state,
          phase: "failed",
          needsReconciliation: Boolean(sched?.idempotency_key),
          progressPct: job.progress_pct || 0,
          userMessageVi:
            sched?.idempotency_key ? "Kiểm tra YouTube Studio để xác nhận video đã được tải lên hay chưa." :
            job.user_message_vi ||
            "Chưa tải được video lên YouTube. Vui lòng kiểm tra kết nối kênh hoặc thử lại.",
          suggestedAction:
            job.suggested_action ||
            "Kiểm tra lại kết nối YouTube trong Cấu hình hoặc xem chi tiết trong Tiến trình chạy.",
          technicalError: job.error || sched?.error || "",
          logs: job.logs || "",
        });
      } catch (err) {
        if (cancelled) return;
        pollFailures += 1;
        if (pollFailures >= 3) {
          onChangeState({
            ...state,
            phase: "failed",
            userMessageVi: "Không theo dõi được tiến trình tải lên YouTube.",
            suggestedAction: "Mở Tiến trình chạy để kiểm tra trạng thái thực tế của video.",
            technicalError: (err as Error).message,
          });
          return;
        }
        timer = window.setTimeout(poll, 1500);
      }
    };

    timer = window.setTimeout(poll, 700);
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [isUploading, jobId, scheduleId]); // eslint-disable-line react-hooks/exhaustive-deps

  if (!state) return null;

  const studioUrl = state.youtubeVideoId
    ? `https://studio.youtube.com/video/${encodeURIComponent(state.youtubeVideoId)}/edit`
    : null;
  const studioAnalyticsUrl = state.youtubeVideoId
    ? `https://studio.youtube.com/video/${encodeURIComponent(state.youtubeVideoId)}/analytics`
    : null;

  const handleRetryClick = async () => {
    if (!onRetry || !state.scheduleId || retryBusy) return;
    setRetryBusy(true);
    try {
      await onRetry(state.scheduleId);
    } finally {
      setRetryBusy(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 bg-[#0F172A]/45 backdrop-blur-[1px] flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
    >
      <div className="w-full max-w-md rounded-2xl bg-white border border-[#E2E8F0] shadow-xl p-6 space-y-4">
        {/* Header */}
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            {state.phase === "uploading" && (
              <div className="w-10 h-10 rounded-xl bg-[#EEF2FF] text-[#4F46E5] flex items-center justify-center shrink-0">
                <Loader2 className="w-5 h-5 animate-spin" strokeWidth={2} />
              </div>
            )}
            {state.phase === "uploaded" && (
              <div className="w-10 h-10 rounded-xl bg-[#DCFCE7] text-[#15803D] flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-5 h-5" strokeWidth={2} />
              </div>
            )}
            {state.phase === "duplicate" && (
              <div className="w-10 h-10 rounded-xl bg-[#FEF3C7] text-[#B45309] flex items-center justify-center shrink-0">
                <AlertTriangle className="w-5 h-5" strokeWidth={2} />
              </div>
            )}
            {state.phase === "failed" && (
              <div className="w-10 h-10 rounded-xl bg-[#FEE2E2] text-[#B91C1C] flex items-center justify-center shrink-0">
                <XCircle className="w-5 h-5" strokeWidth={2} />
              </div>
            )}

            <div>
              <h2 className="text-base font-bold text-[#0F172A]">
                {state.phase === "uploading" && "Đang tải lên YouTube..."}
                {state.phase === "uploaded" && "Đã tải lên YouTube"}
                {state.phase === "duplicate" && "Đã bỏ qua vì video bị trùng"}
                {state.phase === "failed" && "Chưa đăng được lên YouTube"}
              </h2>
              <p className="text-xs text-[#64748B] mt-0.5 line-clamp-2">{state.title}</p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng hộp thoại"
            className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F1F5F9]"
          >
            <X className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        {/* Body per phase */}
        {state.phase === "uploading" && (
          <div className="space-y-3 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-[#64748B]">Đang gửi lên kênh {state.channelTitle}</span>
              <span className="font-bold text-[#4F46E5] tabular-nums">
                {Math.min(99, Math.max(5, state.progressPct || 10))}%
              </span>
            </div>
            <div className="w-full h-2.5 rounded-full bg-[#EEF2FF] overflow-hidden">
              <div
                className="h-full rounded-full bg-[#4F46E5] transition-all duration-300"
                style={{ width: `${Math.min(99, Math.max(10, state.progressPct || 10))}%` }}
              />
            </div>
            <p className="text-[11px] text-[#64748B] leading-relaxed">
              Quá trình tải lên chạy ở chế độ nền. Bạn có thể chờ ở đây để xem kết quả ngay hoặc bấm
              “Ẩn hộp thoại” để tiếp tục làm việc khác.
            </p>
          </div>
        )}

        {state.phase === "uploaded" && (
          <div className="space-y-3 text-xs">
            <div className="rounded-xl bg-[#F0FDF4] border border-[#BBF7D0] p-3.5 space-y-2">
              <div className="flex justify-between gap-2">
                <span className="text-[#166534]">Kênh YouTube</span>
                <span className="font-semibold text-[#14532D]">{state.channelTitle}</span>
              </div>
              {state.video && <YouTubeStatus video={state.video} />}
            </div>
            {state.video?.error && <p className="text-amber-800">{state.video.error}</p>}
            {state.warning && <p className="text-amber-800">{state.warning}</p>}
            <p className="text-[#475569]">YouTube đã nhận video. Theo dõi tình trạng xử lý trong mục YouTube.</p>
          </div>
        )}

        {state.phase === "duplicate" && (
          <div className="space-y-3 text-xs">
            <div className="rounded-xl bg-[#FEF3C7] border border-[#FDE68A] p-3.5 text-[#92400E] leading-relaxed">
              {state.userMessageVi ||
                "Video này đã từng đăng trên kênh này rồi. Hệ thống tự động bỏ qua để tiết kiệm hạn mức đăng YouTube hôm nay."}
            </div>
          </div>
        )}

        {state.phase === "failed" && (
          <div className="space-y-3 text-xs">
            <div className="rounded-xl bg-[#FEE2E2] border border-[#FECACA] p-3.5 space-y-1.5 text-[#991B1B]">
              <div className="font-semibold leading-relaxed">
                {state.userMessageVi || "Chưa tải được video lên YouTube."}
              </div>
              {state.suggestedAction && (
                <div className="text-[11px] leading-relaxed">
                  <strong>Gợi ý:</strong> {state.suggestedAction}
                </div>
              )}
            </div>

            {(state.technicalError || state.logs) && (
              <Accordion title="Xem chi tiết kỹ thuật">
                <pre className="whitespace-pre-wrap break-words font-mono text-[10px] text-[#475569] max-h-36 overflow-y-auto">
                  {[state.technicalError, state.logs].filter(Boolean).join("\n\n")}
                </pre>
              </Accordion>
            )}
          </div>
        )}

        {/* Footer Actions */}
        <div className="flex flex-wrap items-center justify-end gap-2 pt-2">
          {state.phase === "uploading" && (
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
            >
              Ẩn hộp thoại
            </button>
          )}

          {(state.phase === "uploaded" || state.phase === "duplicate") && (
            <>
              <button
                type="button"
                onClick={onClose}
                className="px-4 py-2 rounded-xl border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
              >
                Đóng
              </button>
              <button type="button" className="text-xs text-[#4F46E5] font-semibold" onClick={() => {
                onClose();
                navigate("/videos?filter=all" + (state.video ? "&channel=" + encodeURIComponent(state.video.channel_id) : ""));
              }}>Theo dõi video</button>
              {studioAnalyticsUrl && (
                <a
                  href={studioAnalyticsUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl border border-[#C7D2FE] bg-[#EEF2FF] hover:bg-[#E0E7FF] text-xs font-semibold text-[#4F46E5]"
                >
                  <ExternalLink className="w-3.5 h-3.5" strokeWidth={1.75} />
                  Analytics
                </a>
              )}
              {studioUrl && (
                <a
                  href={studioUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-semibold text-white"
                >
                  <ExternalLink className="w-3.5 h-3.5" strokeWidth={1.75} />
                  Mở YouTube Studio
                </a>
              )}
            </>
          )}

          {state.phase === "failed" && (
            <>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  navigate("/queue");
                }}
                className="px-3.5 py-2 rounded-xl border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
              >
                Xem Tiến trình chạy
              </button>
              {onRetry && state.scheduleId && !state.needsReconciliation && (
                <button
                  type="button"
                  disabled={retryBusy}
                  onClick={handleRetryClick}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-50 text-xs font-semibold text-white"
                >
                  <RotateCcw className="w-3.5 h-3.5" strokeWidth={1.75} />
                  {retryBusy ? "Đang thử lại..." : "Thử lại"}
                </button>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
