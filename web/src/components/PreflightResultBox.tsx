import { AlertTriangle, CheckCircle2, X } from "lucide-react";
import type { PreflightCheckResponse } from "../types";

export function PreflightResultBox({
  result,
  onClose,
}: {
  result: PreflightCheckResponse;
  onClose?: () => void;
}) {
  const { tools, disk, youtube } = result.checks || {};
  const rows: Array<{ label: string; ok: boolean; detail: string }> = [];

  if (tools) {
    rows.push({
      label: "FFmpeg / FFprobe",
      ok: Boolean(tools.ok),
      detail: tools.ok
        ? "Sẵn sàng"
        : `Thiếu: ${[!tools.ffmpeg && "ffmpeg", !tools.ffprobe && "ffprobe"].filter(Boolean).join(", ")}`,
    });
  }
  if (disk) {
    rows.push({
      label: "Ổ đĩa trống",
      ok: Boolean(disk.ok),
      detail:
        disk.free_gb !== undefined
          ? `${disk.free_gb.toFixed(1)} GB trống (yêu cầu ≥ ${disk.min_free_gb ?? 5} GB)`
          : disk.error || "Không kiểm tra được",
    });
  }
  if (youtube) {
    rows.push({
      label: "OAuth YouTube",
      ok: Boolean(youtube.oauth_ok),
      detail:
        youtube.reason === "no_channel"
          ? "Chưa kết nối kênh"
          : youtube.oauth_ok
          ? "Token hợp lệ"
          : youtube.error || "Xác thực thất bại",
    });
    if (youtube.quota_remaining !== undefined) {
      const minQ = youtube.min_quota ?? 1650;
      rows.push({
        label: "Quota hôm nay",
        ok: youtube.quota_remaining >= minQ,
        detail: `Còn ${youtube.quota_remaining.toLocaleString("vi-VN")} units (cần ≥ ${minQ.toLocaleString("vi-VN")})`,
      });
    }
  }

  return (
    <div
      className={`rounded-2xl border p-4 space-y-2.5 text-xs ${
        result.ok
          ? "bg-[#F0FDF4] border-[#BBF7D0] text-[#166534]"
          : "bg-[#FEF3C7] border-[#FDE68A] text-[#92400E]"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 font-bold">
          {result.ok ? (
            <CheckCircle2 className="w-4 h-4 text-[#15803D]" strokeWidth={2} />
          ) : (
            <AlertTriangle className="w-4 h-4 text-[#B45309]" strokeWidth={2} />
          )}
          <span>{result.ok ? "Hệ thống sẵn sàng sản xuất & đăng video" : "Phát hiện mục cần lưu ý trước khi đăng"}</span>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng kết quả kiểm tra"
            className="p-1 rounded-lg hover:bg-black/5"
          >
            <X className="w-3.5 h-3.5" strokeWidth={2} />
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2">
        {rows.map((r) => (
          <div
            key={r.label}
            className="rounded-xl bg-white/80 border border-black/5 px-3 py-2 flex flex-col gap-0.5"
          >
            <div className="flex items-center justify-between gap-1">
              <span className="font-semibold text-[#0F172A]">{r.label}</span>
              <span
                className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${
                  r.ok ? "bg-[#DCFCE7] text-[#15803D]" : "bg-[#FEE2E2] text-[#B91C1C]"
                }`}
              >
                {r.ok ? "Đạt" : "Cảnh báo"}
              </span>
            </div>
            <span className="text-[11px] text-[#475569]">{r.detail}</span>
          </div>
        ))}
      </div>

      {result.errors_vi.length > 0 && (
        <ul className="list-disc list-inside text-[11px] space-y-0.5">
          {result.errors_vi.map((err, i) => (
            <li key={i}>{err}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
