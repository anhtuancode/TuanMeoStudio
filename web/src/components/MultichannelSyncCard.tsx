import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { ChannelSelection, MultichannelChannelResult, PublishSchedule } from "../types";
import type { ToastTone } from "./Toast";

const names: Record<string, string> = {
  export_pack: "Gói trên máy", tiktok: "TikTok", facebook_reels: "Facebook Reels", webhook: "Webhook",
};
const labels: Record<string, string> = {
  INBOX: "Đã gửi vào hộp thư nháp", SELF_ONLY: "Đã gửi ở chế độ Chỉ mình tôi",
  SUBMITTED: "Đã gửi, chờ Facebook xử lý", SENT: "Đã gửi", SENDING: "Cần đối soát",
  UNCERTAIN: "Cần đối soát", NOT_CONFIGURED: "Chưa kết nối", DESTINATION_CHANGED: "Kết nối đã đổi",
};

export function DeliveryStatus({ video, onNotify }: {
  video: PublishSchedule;
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const plan = video.distribution;
  const retry = useMutation({
    mutationFn: (target: string) => api.syncProjectMultichannel(video.project_slug, {
      targets: [target], schedule_id: video.id, video_sha256: video.approved_video_sha256 || "",
      tiktok_caption: plan?.captions?.tiktok.caption, facebook_caption: plan?.captions?.facebook_reels.caption,
    }),
    onSuccess: ({ sync }, target) => {
      const result = sync.results[target];
      onNotify(result.message, result.ok ? "success" : "error");
      qc.invalidateQueries({ queryKey: ["schedules"] });
      qc.invalidateQueries({ queryKey: ["multichannel", video.project_slug] });
    },
    onError: err => onNotify(err.message, "error"),
  });
  const targets = new Set(["tiktok", "facebook_reels", ...(plan?.targets || [])]);
  return (
    <div className="space-y-1 text-xs text-[var(--studio-muted)]">
      {Array.from(targets).map(key => {
        const result = plan?.results?.[key];
        const selected = plan?.targets?.includes(key);
        const caption = plan?.sent_captions?.[key] || (key === "tiktok" ? plan?.captions?.tiktok.caption
          : key === "facebook_reels" ? plan?.captions?.facebook_reels.caption : undefined);
        const canRetry = result && !result.ok && !["UNCERTAIN", "SENDING", "DESTINATION_CHANGED"].includes(result.status || "");
        const waiting = video.status === "SKIPPED_DUPLICATE" ? "Bỏ qua bản trùng" :
          video.status === "FAILED" || plan?.state === "FAILED" ? "Cần kiểm tra" :
          video.status === "UPLOADED" && video.youtube_privacy_status === "private" && video.mode !== "scheduled"
            ? "Đang giữ riêng tư" : "Chờ YouTube phát hành";
        return (
          <div key={key} className="break-words">
            <span className="font-semibold text-[var(--studio-text)]">{names[key]}</span>
            <span className={result && !result.ok ? "text-[var(--studio-danger)]" : ""}>
              {" · "}{result ? labels[result.status || ""] || (result.ok ? "Đã xuất" : result.message)
                : selected ? waiting : "Chưa chọn"}
            </span>
            {canRetry && <button type="button" disabled={retry.isPending}
              className="ml-2 font-semibold text-[var(--studio-accent)]" onClick={() => retry.mutate(key)}>Thử lại</button>}
            {selected && caption && <details>
              <summary className="cursor-pointer">Lời dẫn {result?.video_id || result?.publish_id || ""}</summary>
              <p className="whitespace-pre-wrap">{caption}</p>
            </details>}
          </div>
        );
      })}
      {plan?.error && <p role="alert" className="text-[var(--studio-danger)]">{plan.error}</p>}
      {plan?.synced_at && <p>{new Date(plan.synced_at).toLocaleString("vi-VN")}</p>}
    </div>
  );
}

export function MultichannelSyncCard({ slug, videoHash, selection, onChange, canSchedule, published, onNotify }: {
  slug: string;
  videoHash?: string;
  selection: ChannelSelection | null;
  onChange: (next: ChannelSelection) => void;
  canSchedule: boolean;
  published?: PublishSchedule;
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const [confirm, setConfirm] = useState<string>();
  const query = useQuery({
    queryKey: ["multichannel", slug], queryFn: () => api.getProjectMultichannel(slug),
    refetchInterval: published ? 5000 : false,
  });
  const data = query.data;
  const ready = data?.readiness;
  useEffect(() => {
    if (!data || selection) return;
    const targets: string[] = [];
    if (data.readiness.auto_sync_on_youtube) {
      targets.push("export_pack");
      if (data.readiness.tiktok.configured) targets.push("tiktok");
      if (data.readiness.facebook_reels.configured) targets.push("facebook_reels");
      if (data.readiness.webhook.configured) targets.push("webhook");
    }
    onChange({ targets, tiktok_caption: data.captions.tiktok.caption, facebook_caption: data.captions.facebook_reels.caption });
  }, [data, selection, onChange]);

  const sync = useMutation({
    mutationFn: (target: string) => api.syncProjectMultichannel(slug, {
      targets: [target], video_sha256: videoHash, tiktok_caption: selection?.tiktok_caption,
      facebook_caption: selection?.facebook_caption, schedule_id: target === "export_pack" ? undefined : published?.id,
    }),
    onSuccess: ({ sync: snapshot }, target) => {
      const result = snapshot.results[target];
      onNotify(result.message, result.ok ? "success" : "error");
      qc.invalidateQueries({ queryKey: ["multichannel", slug] });
      qc.invalidateQueries({ queryKey: ["schedules"] });
    },
    onError: err => onNotify(err.message, "error"),
    onSettled: () => setConfirm(undefined),
  });

  if (query.isError) return <p role="alert">{query.error.message}</p>;
  if (!ready || !selection) return <p role="status">Đang kiểm tra kết nối…</p>;
  const last = data?.last_sync?.results;
  const blocked = published && (published.youtube_upload_status !== "processed" ||
    published.youtube_privacy_status === "private" || published.mode === "private_draft" ||
    (published.mode === "scheduled" && published.youtube_privacy_status !== "public"));
  const destinations = [
    { key: "tiktok", label: ready.tiktok.mode === "direct" ? "TikTok · Chỉ mình tôi" : "TikTok · Hộp thư nháp",
      configured: ready.tiktok.configured, field: "tiktok_caption" as const },
    { key: "facebook_reels", label: "Facebook Reels · Đăng lên Fanpage", configured: ready.facebook_reels.configured,
      field: "facebook_caption" as const },
  ];
  const toggle = (key: string) => onChange({ ...selection, targets: selection.targets.includes(key)
    ? selection.targets.filter(item => item !== key) : [...selection.targets, key] });
  const status = (result?: MultichannelChannelResult) => result && (
    <p role="status" className={`text-xs break-words ${result.ok ? "text-[var(--studio-success)]" : "text-[var(--studio-danger)]"}`}>
      {result.message}
    </p>
  );
  return (
    <section className="studio-card p-4 space-y-3 text-[13px]">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="font-semibold text-[var(--studio-title)]">TikTok và Facebook Reels</h3>
        <Link to="/settings" className="font-semibold text-[var(--studio-accent)]">Kết nối tài khoản</Link>
      </div>
      <p className="text-xs text-[var(--studio-muted)]">
        {published ? "Trạng thái của bản đã tải lên YouTube." : canSchedule
          ? "Đánh dấu kênh để gửi sau khi YouTube phát hành. Nút gửi ngay hoạt động độc lập."
          : "Chế độ riêng tư trên YouTube tắt đồng bộ tự động. Bạn vẫn có thể xuất gói trên máy."}
      </p>
      {destinations.map(({ key, label, configured, field }) => {
        const result = last?.[key];
        const locked = result && (result.ok || ["SENDING", "UNCERTAIN"].includes(result.status || ""));
        return (
          <div key={key} className="space-y-2 border-t border-[var(--studio-border)] pt-3">
            <div className="flex items-center justify-between gap-2 flex-wrap">
              <label className="flex items-center gap-2 font-semibold">
                {!published && canSchedule && configured && <input type="checkbox" checked={selection.targets.includes(key)}
                  onChange={() => toggle(key)} aria-label={`Tự động gửi ${label}`} />}
                {label}
              </label>
              {!configured && <span className="text-xs text-[var(--studio-muted)]">Chưa kết nối</span>}
            </div>
            <textarea aria-label={`Lời dẫn ${label}`} className="studio-input w-full px-3 py-2" rows={3}
              maxLength={2200} value={selection[field]} onChange={e => onChange({ ...selection, [field]: e.target.value })} />
            {status(result)}
            {configured && !locked && !blocked && !published?.distribution?.targets?.includes(key) && (
              <div className="flex flex-wrap gap-2 items-center">
                {confirm === key && <span className="text-xs">Gửi ngay đến {label}?</span>}
                <button type="button" disabled={!data?.video_ready || sync.isPending} className="studio-btn-secondary px-3 py-2 rounded-lg"
                  onClick={() => confirm === key ? sync.mutate(key) : setConfirm(key)}>
                  {confirm === key ? "Xác nhận gửi" : result ? "Thử lại" : "Gửi ngay"}
                </button>
                {confirm === key && <button type="button" onClick={() => setConfirm(undefined)}>Hủy</button>}
              </div>
            )}
          </div>
        );
      })}
      {published && <DeliveryStatus video={published} onNotify={onNotify} />}
      {canSchedule && !published && ["export_pack", "webhook"].filter(key => key === "export_pack" || ready.webhook.configured).map(key => (
        <label key={key} className="flex items-center gap-2">
          <input type="checkbox" checked={selection.targets.includes(key)} onChange={() => toggle(key)} />
          {key === "export_pack" ? "Tự xuất gói khi YouTube phát hành" : "Gửi webhook khi YouTube phát hành"}
        </label>
      ))}
      <button type="button" disabled={!data?.video_ready || sync.isPending} onClick={() => sync.mutate("export_pack")}
        className="studio-btn-secondary w-full rounded-xl px-3 py-2.5 font-semibold">
        {sync.isPending ? "Đang xử lý…" : "Xuất MP4 và hai lời dẫn trên máy"}
      </button>
      {status(last?.export_pack)}
    </section>
  );
}
