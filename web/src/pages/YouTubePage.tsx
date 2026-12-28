import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Link2, RefreshCw, ShieldCheck, UploadCloud } from "lucide-react";
import { api } from "../api";
import { LoadingButton } from "../components/LoadingUI";
import { PreflightResultBox } from "../components/PreflightResultBox";
import { ToastStack, useToast } from "../components/Toast";
import { DeliveryStatus } from "../components/MultichannelSyncCard";
import { YouTubeStatus, vnTime } from "../components/YouTubeStatus";
import type { PreflightCheckResponse, PublishSchedule } from "../types";

const filters = [
  { id: "all", label: "Tất cả" },
  { id: "progress", label: "Đang xử lý" },
  { id: "scheduled", label: "Đã hẹn giờ" },
  { id: "public", label: "Công khai" },
  { id: "private", label: "Riêng tư / Ẩn" },
  { id: "issues", label: "Cần kiểm tra" },
  { id: "other", label: "Chưa tải / Trùng" },
];

function group(video: PublishSchedule) {
  if (["FAILED", "PARTIAL"].includes(video.distribution?.state || "") || video.status === "FAILED" || ["failed", "rejected", "deleted", "unavailable"].includes(video.youtube_upload_status ?? "")) return "issues";
  if (video.status === "UPLOADING" || video.youtube_upload_status === "uploaded") return "progress";
  if (video.status !== "UPLOADED") return "other";
  if (video.youtube_publish_at) return "scheduled";
  if (video.youtube_privacy_status === "public") return "public";
  if (video.scheduled_at && !video.last_synced_at) return "progress";
  return "private";
}

export default function YouTubePage() {
  const qc = useQueryClient();
  const { toasts, showToast, dismiss } = useToast(3500);
  const [params, setParams] = useSearchParams();
  const channelId = params.get("channel") || "";
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [check, setCheck] = useState<PreflightCheckResponse | null>(null);
  const channelsQ = useQuery({ queryKey: ["youtube-channels"], queryFn: api.listYouTubeChannels, refetchInterval: 60000 });
  const videosQ = useQuery({
    queryKey: ["schedules", "channel", channelId],
    queryFn: () => api.listSchedules(undefined, true, channelId),
    refetchInterval: 5000,
  });
  const jobsQ = useQuery({ queryKey: ["jobs"], queryFn: api.listJobs, refetchInterval: 2500 });
  const channels = channelsQ.data?.channels ?? [];
  const visibleChannels = channels.filter(c => !channelId || c.id === channelId);
  const videos = videosQ.data?.schedules ?? [];
  const shown = videos.filter(s =>
    (filter === "all" || group(s) === filter) &&
    [s.title, s.project_slug, s.youtube_video_id].some(v => v?.toLowerCase().includes(search.trim().toLowerCase()))
  );
  const connect = useMutation({
    mutationFn: api.getYouTubeAuthUrl,
    onSuccess: res => { window.location.href = res.auth_url; },
    onError: err => showToast(err.message, "error"),
  });
  const preflight = useMutation({
    mutationFn: () => api.getPreflightCheck(channelId || channels[0]?.id, channels.length > 0),
    onSuccess: setCheck,
    onError: err => showToast(err.message, "error"),
  });
  const sync = useMutation({
    mutationFn: async () => {
      const active = visibleChannels.filter(c => c.status === "ACTIVE");
      const results = [];
      for (const c of active) {
        try {
          results.push(await api.syncYouTubeChannelVideos(c.id));
        } catch (err) {
          showToast(c.title + " · " + (err as Error).message, "error");
        }
      }
      return results;
    },
    onSuccess: results => {
      const count = results.reduce((total, r) => total + r.updated, 0);
      if (results.length) showToast("Đã cập nhật " + count + " video trên " + results.length + " kênh.");
      for (const key of ["schedules", "youtube-channels", "dashboard-overview"]) qc.invalidateQueries({queryKey: [key]});
    },
  });
  const chooseChannel = (id: string) => {
    setCheck(null);
    setParams(id ? { channel: id } : {}, { replace: true });
  };

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap gap-3 items-start justify-between">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">Phát hành đa kênh</h1>
          <p className="text-[14px] text-[var(--studio-muted)] mt-1">
            Theo dõi trạng thái đăng tải và lịch phát video trên từng kênh
          </p>
        </div>
        <div className="flex gap-2 flex-wrap">
          <LoadingButton size="sm" variant="secondary" loading={preflight.isPending} onClick={() => preflight.mutate()}
            icon={<ShieldCheck size={15} />}>Kiểm tra kết nối</LoadingButton>
          <LoadingButton size="sm" variant="secondary" loading={connect.isPending} onClick={() => connect.mutate()}
            icon={<Link2 size={15} />}>Kết nối kênh</LoadingButton>
          <LoadingButton size="sm" loading={sync.isPending} disabled={!visibleChannels.some(c => c.status === "ACTIVE")}
            onClick={() => sync.mutate()} icon={<RefreshCw size={15} />}>
            {channelId ? "Đồng bộ kênh" : "Đồng bộ tất cả"}
          </LoadingButton>
        </div>
      </header>
      {check && <PreflightResultBox result={check} onClose={() => setCheck(null)} />}
      {channelsQ.isError && <p role="alert" className="text-sm text-[var(--studio-danger)]">{channelsQ.error.message}</p>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {channels.map(c => (
          <button key={c.id} type="button" aria-pressed={c.id === channelId}
            onClick={() => chooseChannel(c.id === channelId ? "" : c.id)}
            className={`border rounded-2xl p-4 text-left flex gap-3 items-start transition-all cursor-pointer ${
              channelId === c.id
                ? "border-[var(--studio-accent)] bg-[var(--studio-accent-soft)]"
                : "border-[var(--studio-border)] bg-[var(--studio-surface)] hover:border-[var(--studio-border-strong)]"
            }`}>
            {c.avatar_url ? <img src={c.avatar_url} alt="" className="w-10 h-10 rounded-full" /> :
              <div className="w-10 h-10 shrink-0 rounded-full grid place-items-center bg-[var(--studio-accent-soft)] text-[var(--studio-accent)]"><UploadCloud size={19} /></div>}
            <div className="min-w-0 space-y-1">
              <div className="font-semibold text-[14px] text-[var(--studio-title)] truncate">{c.title}</div>
              <div className="text-[12.5px] text-[var(--studio-success)] font-medium">
                {c.status === "ACTIVE" ? (c.is_verified_audit ? "Đã kết nối ✓" : "Chỉ tải riêng tư") : "Cần kết nối lại"}
              </div>
              <div className="text-[12.5px] text-[var(--studio-muted)]">Hôm nay · {c.uploads_used_today ?? 0} video đã tải lên</div>
            </div>
          </button>
        ))}
      </div>
      <section className="studio-card p-5 space-y-4">
        <div className="flex flex-wrap gap-3 items-center justify-between">
          <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">
            {visibleChannels.length === 1 && channelId ? visibleChannels[0].title : "Tất cả kênh"} · {videos.length} video
          </h2>
          <div className="flex flex-wrap gap-2 items-center">
            {channelId && (
              <button className="text-[13px] font-semibold text-[var(--studio-accent)] cursor-pointer" onClick={() => chooseChannel("")}>
                Xem tất cả kênh
              </button>
            )}
            <input type="search" placeholder="Tìm theo tên video..." aria-label="Tìm video" value={search}
              onChange={e => setSearch(e.target.value)} className="studio-input py-2 px-3 text-[13px]" />
          </div>
        </div>
        <div className="flex flex-wrap gap-1.5">
          {filters.map(item => (
            <button key={item.id} type="button" aria-pressed={filter === item.id} onClick={() => setFilter(item.id)}
              className={`px-3 py-1.5 rounded-full font-semibold text-[12.5px] transition-colors cursor-pointer ${
                filter === item.id
                  ? "bg-[var(--studio-title)] text-[var(--studio-bg)]"
                  : "bg-[var(--studio-surface-2)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}>
              {item.label} ({item.id === "all" ? videos.length : videos.filter(v => group(v) === item.id).length})
            </button>
          ))}
        </div>
        {videosQ.isError && <div role="alert" className="text-[var(--studio-danger)] text-sm">{videosQ.error.message}</div>}
        {!videosQ.isLoading && !shown.length && (
          <div className="py-10 text-[13.5px] text-center text-[var(--studio-muted)]">
            {videos.length ? "Không có video phù hợp." : "Chưa có video nào được đăng lên YouTube."}
            <Link to="/videos" className="ml-2 text-[var(--studio-accent)] font-semibold hover:underline">Mở Kho video</Link>
          </div>
        )}
        <div className="divide-y divide-[var(--studio-border)]">
          {shown.map(s => {
            const job = jobsQ.data?.jobs.find(j => j.stage === "publish" && j.params?.schedule_id === s.id);
            const studio = s.youtube_video_id && "https://studio.youtube.com/video/" + encodeURIComponent(s.youtube_video_id);
            const channel = channels.find(c => c.id === s.channel_id);
            return (
              <article key={s.id} className="py-4 grid gap-3 md:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)_auto] items-start">
                <div className="space-y-1 min-w-0">
                  <h3 className="text-[14.5px] font-semibold text-[var(--studio-title)] break-words">{s.title}</h3>
                  <p className="text-[13px] text-[var(--studio-muted)]">{channel?.title || "Kênh YouTube"} · {vnTime(s.created_at)}</p>
                  {s.error && <p className="text-[12.5px] text-[var(--studio-warning)]">{s.error}</p>}
                  {s.status === "UPLOADING" && <progress className="h-1.5 max-w-full accent-[var(--studio-accent)]" value={job?.progress_pct} max={100} />}
                </div>
                <div className="space-y-1">
                  <YouTubeStatus video={s} />
                  <DeliveryStatus video={s} onNotify={showToast} />
                  {s.comment_status && s.comment_status !== "NONE" && (
                    <div className="text-[12.5px] text-[var(--studio-muted)]">{s.comment_status === "POSTED" ? "Đã gửi bình luận" :
                      s.comment_status === "PENDING" ? "Chờ công khai để bình luận" :
                      s.comment_status === "POSTING" ? "Đang gửi bình luận" : "Chưa gửi bình luận"} {s.comment_error}</div>
                  )}
                </div>
                <div className="flex flex-wrap md:justify-end gap-2 text-[12.5px] font-semibold">
                  <Link
                    to={`/projects/${encodeURIComponent(s.project_slug)}?step=publish&channel=${encodeURIComponent(s.channel_id)}`}
                    className="studio-btn-secondary px-3 py-1.5 rounded-lg"
                  >
                    Mở dự án
                  </Link>
                  {studio && (
                    <a href={studio + "/analytics"} target="_blank" rel="noopener noreferrer" className="studio-btn-secondary inline-flex items-center gap-1 px-3 py-1.5 rounded-lg">
                      Thống kê <ExternalLink size={12} />
                    </a>
                  )}
                  {s.status === "UPLOADED" && studio && (
                    <Link to={`/?retention=${encodeURIComponent(s.id)}`} className="px-2 py-1.5 text-[var(--studio-muted)] hover:text-[var(--studio-accent)]">
                      Giữ chân
                    </Link>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      </section>
      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}
