import type { PublishSchedule } from "../types";
import { StatusBadge, type BadgeTone } from "./StatusBadge";

export function vnTime(value?: string | null) {
  if (!value) return "";
  return new Date(value).toLocaleString("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh", dateStyle: "short", timeStyle: "short", hourCycle: "h23",
  });
}

export function videoStatus(s: PublishSchedule): { label: string; tone: BadgeTone } {
  if (s.status === "UPLOADING") return { label: "Đang tải lên", tone: "info" };
  if (s.status === "FAILED") return { label: "Tải lên thất bại", tone: "danger" };
  if (s.status === "SKIPPED_DUPLICATE") return { label: "Đã bỏ qua bản trùng", tone: "neutral" };
  if (s.status !== "UPLOADED") return { label: "Chưa tải lên", tone: "neutral" };
  switch (s.youtube_upload_status) {
    case "failed": return { label: "Xử lý thất bại", tone: "danger" };
    case "rejected": return { label: "YouTube từ chối", tone: "danger" };
    case "deleted": return { label: "Đã xóa trên YouTube", tone: "danger" };
    case "unavailable": return { label: "Không tìm thấy trên YouTube", tone: "warning" };
    case "uploaded": return { label: "YouTube đang xử lý", tone: "info" };
  }
  if (s.youtube_privacy_status === "public") return { label: "Công khai", tone: "success" };
  if (s.youtube_privacy_status === "unlisted") return { label: "Không công khai", tone: "info" };
  if (s.youtube_publish_at) return { label: "YouTube đã hẹn giờ", tone: "info" };
  if (s.scheduled_at && !s.last_synced_at) return { label: "Chờ xác nhận giờ", tone: "warning" };
  if (s.youtube_privacy_status === "private") return { label: "Riêng tư", tone: "neutral" };
  return { label: "Đã tải lên", tone: "info" };
}

export function YouTubeStatus({ video }: { video: PublishSchedule }) {
  const time = video.youtube_publish_at;
  const reason = video.youtube_status_reason;
  return (
    <div className="space-y-1.5 text-xs">
      <StatusBadge {...videoStatus(video)} dot />
      {time && video.youtube_privacy_status === "private" && !["failed", "rejected", "unavailable", "deleted"].includes(video.youtube_upload_status ?? "") && (
        <div className="text-[#334155] font-medium">Công khai lúc {vnTime(time)} (GMT+7)</div>
      )}
      {!time && video.scheduled_at && !video.last_synced_at && (
        <div className="text-[#64748B]">Giờ yêu cầu {vnTime(video.scheduled_at)} (GMT+7)</div>
      )}
      {reason && reason !== "missing" && <div className="text-[#B91C1C]">{reason}</div>}
      {video.last_synced_at && <div className="text-[#64748B]">Cập nhật {vnTime(video.last_synced_at)}</div>}
    </div>
  );
}
