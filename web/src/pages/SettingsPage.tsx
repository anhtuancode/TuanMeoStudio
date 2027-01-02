import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  Link2,
  RefreshCw,
  Save,
  ShieldCheck,
  Trash2,
  XCircle,
} from "lucide-react";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { LoadingButton } from "../components/LoadingUI";
import { PreflightResultBox } from "../components/PreflightResultBox";
import { StatusBadge } from "../components/StatusBadge";
import { ToastStack, useToast } from "../components/Toast";
import type { PreflightCheckResponse, YouTubeChannel } from "../types";
import StylesPage from "./StylesPage";

const YOUTUBE_CATEGORIES = [
  { id: "28", label: "Khoa học & Công nghệ" },
  { id: "20", label: "Trò chơi (Roblox / Gaming)" },
  { id: "27", label: "Giáo dục & Mẹo hay" },
  { id: "24", label: "Giải trí" },
  { id: "22", label: "Đời sống & Blog" },
  { id: "1", label: "Phim & Hoạt ảnh" },
];

const SECRET_FIELDS = [
  { key: "GEMINI_API_KEY", label: "Khóa dịch vụ viết kịch bản & dịch (Gemini)" },
  { key: "CLOUDFLARE_API_TOKEN", label: "Khóa tạo ảnh miễn phí (Cloudflare AI)" },
  { key: "FAL_KEY", label: "Khóa tạo chuyển động đám mây (tùy chọn)" },
];

function ChannelDefaultsCard({
  ch,
  onNotify,
}: {
  ch: YouTubeChannel;
  onNotify: (msg: string, isError?: boolean) => void;
}) {
  const qc = useQueryClient();
  const [footer, setFooter] = useState(ch.default_description_footer || "");
  const [tagsText, setTagsText] = useState((ch.default_tags || []).join(", "));
  const [categoryId, setCategoryId] = useState(ch.default_category_id || "22");

  useEffect(() => {
    setFooter(ch.default_description_footer || "");
    setTagsText((ch.default_tags || []).join(", "));
    setCategoryId(ch.default_category_id || "22");
  }, [ch.default_description_footer, ch.default_tags, ch.default_category_id]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.patchYouTubeChannel(ch.id, {
        default_description_footer: footer,
        default_tags: tagsText
          .split(",")
          .map((t) => t.trim())
          .filter(Boolean),
        default_category_id: categoryId,
      }),
    onSuccess: () => {
      onNotify(`Đã lưu mẫu xuất bản mặc định cho kênh ${ch.title}.`);
      qc.invalidateQueries({ queryKey: ["youtube-channels"] });
    },
    onError: (err) => onNotify(`Chưa lưu được mẫu kênh: ${(err as Error).message}`, true),
  });

  const syncMut = useMutation({
    mutationFn: () => api.syncYouTubeChannelProfile(ch.id),
    onSuccess: (res) => {
      setFooter(res.fetched_description || "");
      onNotify(`Đã lấy mô tả kênh từ YouTube cho ${ch.title}.`);
      qc.invalidateQueries({ queryKey: ["youtube-channels"] });
    },
    onError: (err) => onNotify(`Không lấy được mô tả từ YouTube: ${(err as Error).message}`, true),
  });

  const warnings = ch.config_warnings ?? [];

  return (
    <div className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="font-bold text-sm text-[#0F172A]">{ch.title}</span>
        </div>
        <button
          type="button"
          onClick={() => syncMut.mutate()}
          disabled={syncMut.isPending}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#4F46E5] hover:text-[#4338CA]"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${syncMut.isPending ? "animate-spin" : ""}`} strokeWidth={1.75} />
          Lấy mô tả từ YouTube
        </button>
      </div>

      {warnings.map((w, idx) => (
        <div
          key={idx}
          className="rounded-xl border border-[#FDE68A] bg-[#FEF3C7] px-3 py-2 text-xs font-medium text-[#B45309] flex items-start gap-2"
        >
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.75} />
          <span>{w.message} Hãy thay bằng thông tin thật trước khi đăng video hàng loạt.</span>
        </div>
      ))}

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label className="block text-xs font-semibold text-[#334155] mb-1">Chủ đề mặc định trên YouTube</label>
          <select
            value={categoryId}
            onChange={(e) => setCategoryId(e.target.value)}
            className="w-full px-3 py-2 rounded-xl bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
          >
            {YOUTUBE_CATEGORIES.map((c) => (
              <option key={c.id} value={c.id}>
                {c.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-[#334155] mb-1">Từ khóa kênh cố định</label>
          <input
            value={tagsText}
            onChange={(e) => setTagsText(e.target.value)}
            placeholder="tuanmeoai, học ai, công nghệ"
            className="w-full px-3 py-2 rounded-xl bg-white border border-[#E2E8F0] text-xs text-[#0F172A] focus:outline-none focus:border-[#4F46E5]"
          />
        </div>
      </div>

      <div>
        <label className="block text-xs font-semibold text-[#334155] mb-1">
          Chân mô tả tự động nối vào cuối mỗi video
        </label>
        <textarea
          rows={4}
          value={footer}
          onChange={(e) => setFooter(e.target.value)}
          placeholder="Giới thiệu kênh, lời kêu gọi đăng ký, email liên hệ thật..."
          className="w-full px-3 py-2 rounded-xl bg-white border border-[#E2E8F0] text-xs text-[#0F172A] focus:outline-none focus:border-[#4F46E5]"
        />
      </div>

      <LoadingButton
        size="sm"
        loading={saveMut.isPending}
        loadingText="Đang lưu..."
        icon={<Save className="w-3.5 h-3.5" strokeWidth={1.75} />}
        onClick={() => saveMut.mutate()}
      >
        Lưu mẫu kênh
      </LoadingButton>
    </div>
  );
}

type SettingsTab = "youtube" | "styles" | "advanced";

export default function SettingsPage({ liveConnected = true }: { liveConnected?: boolean }) {
  const qc = useQueryClient();
  const { toasts, showToast, dismiss } = useToast(3500);
  const { data } = useQuery({ queryKey: ["settings"], queryFn: api.getSettings });
  const ytQ = useQuery({ queryKey: ["youtube-channels"], queryFn: api.listYouTubeChannels });

  const [tab, setTab] = useState<SettingsTab>("youtube");
  const [secretsInput, setSecretsInput] = useState<Record<string, string>>({});
  const [textModel, setTextModel] = useState("gemini-3.5-flash-lite");
  const [cfAccount, setCfAccount] = useState("");
  const [imageProvider, setImageProvider] = useState("");
  const [forcePrivateUnverified, setForcePrivateUnverified] = useState(false);
  const [autoSyncMultichannel, setAutoSyncMultichannel] = useState(false);
  const [multichannelSyncDir, setMultichannelSyncDir] = useState("");
  const [fbPageId, setFbPageId] = useState("");
  const [tiktokPostMode, setTiktokPostMode] = useState("inbox");
  const [preflightResult, setPreflightResult] = useState<PreflightCheckResponse | null>(null);
  const [aiTestResult, setAiTestResult] = useState<{ ok: boolean; message_vi: string; detail?: string } | null>(null);
  const [cfTestResult, setCfTestResult] = useState<{
    ok: boolean;
    message_vi: string;
    items: Array<{ label: string; account_tail: string; token_tail: string; ok: boolean; error: string }>;
  } | null>(null);

  useEffect(() => {
    if (data) {
      setTextModel(data.config.GEMINI_TEXT_MODEL || "gemini-3.5-flash-lite");
      setCfAccount(data.config.CLOUDFLARE_ACCOUNT_ID || "");
      setImageProvider(data.config.IMAGE_PROVIDER || "");
      setForcePrivateUnverified(
        ["1", "true", "yes", "on"].includes((data.config.FORCE_PRIVATE_UNVERIFIED || "").toLowerCase())
      );
      setAutoSyncMultichannel(
        ["1", "true", "yes", "on"].includes((data.config.AUTO_SYNC_MULTICHANNEL || "").toLowerCase())
      );
      setMultichannelSyncDir(data.config.MULTICHANNEL_SYNC_DIR || "");
      setFbPageId(data.config.FB_PAGE_ID || "");
      setTiktokPostMode(data.config.TIKTOK_POST_MODE || "inbox");
    }
  }, [data]);

  const preflightMut = useMutation({
    mutationFn: () => api.getPreflightCheck(ytQ.data?.channels?.[0]?.id, (ytQ.data?.channels?.length ?? 0) > 0),
    onSuccess: (res) => {
      setPreflightResult(res);
      showToast(
        res.ok ? "Hệ thống sẵn sàng sản xuất & đăng video." : "Phát hiện mục cần lưu ý trước khi đăng.",
        res.ok ? "success" : "error"
      );
    },
    onError: (err) => showToast(`Chưa kiểm tra được: ${(err as Error).message}`, "error"),
  });

  const testAiMut = useMutation({
    mutationFn: api.testAiConnection,
    onSuccess: (res) => {
      setAiTestResult(res);
      showToast(res.message_vi, res.ok ? "success" : "error");
    },
    onError: (err) => {
      setAiTestResult({ ok: false, message_vi: (err as Error).message });
      showToast(`Chưa kiểm tra được AI: ${(err as Error).message}`, "error");
    },
  });

  const testCfMut = useMutation({
    mutationFn: api.testCloudflareConnection,
    onSuccess: (res) => {
      setCfTestResult(res);
      showToast(res.message_vi, res.ok ? "success" : "error");
    },
    onError: (err) => {
      setCfTestResult({ ok: false, message_vi: (err as Error).message, items: [] });
      showToast(`Chưa kiểm tra được Cloudflare: ${(err as Error).message}`, "error");
    },
  });

  const notify = (msg: string, isError = false) =>
    showToast(msg, isError ? "error" : "success");

  const saveMut = useMutation({
    mutationFn: () =>
      api.updateSettings({
        ...secretsInput,
        GEMINI_TEXT_MODEL: textModel,
        CLOUDFLARE_ACCOUNT_ID: cfAccount,
        IMAGE_PROVIDER: imageProvider,
        FORCE_PRIVATE_UNVERIFIED: forcePrivateUnverified ? "true" : "false",
        AUTO_SYNC_MULTICHANNEL: autoSyncMultichannel ? "true" : "false",
        MULTICHANNEL_SYNC_DIR: multichannelSyncDir,
        FB_PAGE_ID: fbPageId,
        TIKTOK_POST_MODE: tiktokPostMode,
      }),
    onSuccess: () => {
      setSecretsInput({});
      notify("Đã lưu cấu hình an toàn trên máy tính của bạn.");
      qc.invalidateQueries({ queryKey: ["settings"] });
    },
    onError: (err) => notify(`Lỗi lưu cấu hình: ${(err as Error).message}`, true),
  });

  const connectYtMut = useMutation({
    mutationFn: api.getYouTubeAuthUrl,
    onSuccess: (res) => {
      window.location.href = res.auth_url;
    },
    onError: (err) => notify(`Chưa mở được đăng nhập YouTube: ${(err as Error).message}`, true),
  });

  const syncVideos = useMutation({
    mutationFn: async (ids: string[]) => {
      let updated = 0;
      for (const id of ids) {
        try {
          updated += (await api.syncYouTubeChannelVideos(id)).updated;
        } catch (err) {
          notify((err as Error).message, true);
        }
      }
      return updated;
    },
    onSuccess: (count) => {
      for (const key of ["schedules", "youtube-channels", "dashboard-overview"]) {
        qc.invalidateQueries({ queryKey: [key] });
      }
      if (count) notify(`Đã cập nhật ${count} video.`);
    },
  });

  const toggleAuditMut = useMutation({
    mutationFn: ({ id, verified }: { id: string; verified: boolean }) =>
      api.patchYouTubeChannel(id, { is_verified_audit: verified }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["youtube-channels"] }),
  });

  const changeLangMut = useMutation({
    mutationFn: ({ id, default_language }: { id: string; default_language: "" | "vi" | "en" }) =>
      api.patchYouTubeChannel(id, { default_language }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["youtube-channels"] }),
  });

  const disconnectYtMut = useMutation({
    mutationFn: (id: string) => api.deleteYouTubeChannel(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["youtube-channels"] }),
  });

  const diag = data?.diagnostics;
  const channels = ytQ.data?.channels ?? [];
  const activeIds = channels.filter(ch => ch.status === "ACTIVE").map(ch => ch.id);
  const globalWarnings = ytQ.data?.config_warnings ?? [];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
            Kênh YouTube &amp; Cài đặt
          </h1>
          <p className="text-[14px] text-[var(--studio-muted)] mt-1">
            Quản lý mẫu đăng kênh, phong cách thương hiệu và các kết nối của xưởng
          </p>
        </div>
        {tab === "advanced" && (
          <LoadingButton
            loading={saveMut.isPending}
            loadingText="Đang lưu..."
            icon={<Save className="w-4 h-4" strokeWidth={1.75} />}
            onClick={() => saveMut.mutate()}
          >
            Lưu thay đổi
          </LoadingButton>
        )}
      </div>

      {/* 3 Clean Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-[var(--studio-border)] pb-3">
        {[
          { key: "youtube" as SettingsTab, label: "Kênh & Mẫu đăng" },
          { key: "styles" as SettingsTab, label: "Phong cách thương hiệu" },
          { key: "advanced" as SettingsTab, label: "Nâng cao & Kết nối" },
        ].map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setTab(t.key)}
            className={`px-4 py-2 rounded-xl text-[13.5px] font-semibold transition-colors cursor-pointer ${
              tab === t.key
                ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] border border-[var(--studio-accent-border)]"
                : "text-[var(--studio-muted)] hover:text-[var(--studio-title)] hover:bg-[var(--studio-surface-2)]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "advanced" && (
        <div className="studio-card p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-[13.5px]">
            <span
              className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                liveConnected ? "bg-[var(--studio-success)]" : "bg-[var(--studio-warning)]"
              }`}
              aria-hidden="true"
            />
            <span className="font-semibold text-[var(--studio-title)]">
              {liveConnected ? "Máy tính đang kết nối ổn định" : "Đang kết nối lại với máy tính"}
            </span>
          </div>
          <span className="text-[12.5px] text-[var(--studio-muted)]">
            Trạng thái xử lý nội bộ &amp; cập nhật tiến độ trực tiếp
          </span>
        </div>
      )}

      {tab === "youtube" && globalWarnings.length > 0 && (
        <div className="rounded-2xl border border-[#FDE68A] bg-[#FEF3C7] p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-[#B45309] shrink-0 mt-0.5" strokeWidth={1.75} />
          <div className="text-sm text-[#B45309] space-y-1">
            <div className="font-bold">Phát hiện thông tin mẫu chưa thay trong mô tả kênh</div>
            <ul className="list-disc list-inside text-xs space-y-0.5">
              {globalWarnings.map((w, i) => (
                <li key={i}>
                  <strong>{w.channel_title}:</strong> {w.message}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}

      {tab === "youtube" && (
      <div className="space-y-6">

      {/* Group 1: YouTube Channels */}
      <div className="rounded-2xl border border-[#E2E8F0] bg-white p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-bold text-base text-[#0F172A]">Danh sách kênh YouTube</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Kết nối kênh YouTube tiếng Việt của bạn. Nếu dùng chung 1 Gmail cho nhiều kênh, ở bước đăng nhập hãy chọn đúng kênh thương hiệu (Brand Channel) muốn kết nối.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            <LoadingButton size="sm" variant="secondary" loading={syncVideos.isPending}
              disabled={!activeIds.length} icon={<RefreshCw size={14} />}
              onClick={() => syncVideos.mutate(activeIds)}>
              Đồng bộ tất cả
            </LoadingButton>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={preflightMut.isPending}
              loadingText="Đang kiểm tra..."
              icon={<ShieldCheck className="w-3.5 h-3.5" strokeWidth={1.75} />}
              onClick={() => preflightMut.mutate()}
            >
              Kiểm tra sẵn sàng
            </LoadingButton>
            <button
              type="button"
              onClick={() => connectYtMut.mutate()}
              disabled={connectYtMut.isPending}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#4F46E5] hover:bg-[#4338CA] text-xs font-semibold text-white shrink-0"
            >
              <Link2 className="w-3.5 h-3.5" strokeWidth={1.75} />
              + Kết nối kênh mới
            </button>
          </div>
        </div>
        {preflightResult && (
          <PreflightResultBox result={preflightResult} onClose={() => setPreflightResult(null)} />
        )}

        <div className="space-y-3">
          {channels.map((ch) => {
            const uploadsUsed = ch.quota_buckets?.uploads_used ?? ch.uploads_used_today ?? 0;
            const uploadsLimit = ch.quota_buckets?.uploads_limit ?? 100;
            const readUsed = ch.quota_buckets?.read_units_used ?? ch.quota_used;
            const readLimit = ch.quota_buckets?.read_units_limit ?? ch.quota_limit;
            return (
              <div
                key={ch.id}
                className="rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-4 flex flex-wrap items-center justify-between gap-4"
              >
                <div className="flex items-center gap-3 min-w-0">
                  {ch.avatar_url ? (
                    <img
                      src={ch.avatar_url}
                      alt={ch.title}
                      className="w-11 h-11 rounded-full object-cover border border-[#E2E8F0] shrink-0"
                    />
                  ) : (
                    <div className="w-11 h-11 rounded-full bg-[#EEF2FF] text-[#4F46E5] font-bold text-sm flex items-center justify-center shrink-0">
                      {(ch.title || "YT").slice(0, 2).toUpperCase()}
                    </div>
                  )}
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-bold text-sm text-[#0F172A] truncate">{ch.title}</span>
                      <StatusBadge
                        tone={ch.status === "ACTIVE" ? "success" : "danger"}
                        label={ch.status !== "ACTIVE" ? "Cần kết nối lại" :
                          (ch.can_schedule ?? ch.is_verified_audit) ? "Đã kết nối" : "Chỉ tải riêng tư"}
                        dot
                      />
                    </div>
                    <div className="text-xs text-[#64748B]">
                      Lượt đăng hôm nay: <strong>{uploadsUsed} / {uploadsLimit} video</strong> • Điểm đọc API: {readUsed.toLocaleString("vi-VN")} / {readLimit.toLocaleString("vi-VN")}
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-3">
                  <button type="button" disabled={syncVideos.isPending || ch.status !== "ACTIVE"}
                    onClick={() => syncVideos.mutate([ch.id])} className="text-xs font-semibold text-[#4F46E5] disabled:opacity-50">
                    Đồng bộ kênh
                  </button>
                  <select
                    value={ch.default_language || "vi"}
                    onChange={(e) =>
                      changeLangMut.mutate({
                        id: ch.id,
                        default_language: e.target.value as "" | "vi",
                      })
                    }
                    aria-label="Ngôn ngữ kênh"
                    className="px-3 py-1.5 rounded-xl bg-white border border-[#E2E8F0] text-xs font-medium text-[#334155]"
                  >
                    <option value="vi">Kênh Tiếng Việt (GMT+7)</option>
                  </select>

                  <label className="inline-flex items-center gap-2 text-xs font-medium text-[#334155] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={ch.is_verified_audit}
                      onChange={(e) =>
                        toggleAuditMut.mutate({ id: ch.id, verified: e.target.checked })
                      }
                      className="accent-[#4F46E5] w-4 h-4"
                    />
                    Đã duyệt đăng tự động
                  </label>

                  <button
                    type="button"
                    onClick={() => disconnectYtMut.mutate(ch.id)}
                    aria-label="Ngắt kết nối kênh"
                    className="p-2 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#FEE2E2] hover:border-[#FECACA] text-[#64748B] hover:text-[#B91C1C]"
                  >
                    <Trash2 className="w-4 h-4" strokeWidth={1.75} />
                  </button>
                </div>
              </div>
            );
          })}

          {channels.length === 0 && (
            <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[#F8FAFC] p-5 text-xs text-[#64748B]">
              Chưa có kênh YouTube nào được kết nối.
              {ytQ.data && !ytQ.data.oauth_configured
                ? " Bạn cần đặt tệp cấu hình ứng dụng Google vào thư mục gốc trước khi kết nối."
                : ""}
            </div>
          )}
        </div>
      </div>

      {/* Group 2: Default Publish Templates Per Channel */}
      {channels.length > 0 && (
        <div className="rounded-2xl border border-[#E2E8F0] bg-white p-6 space-y-4">
          <div>
            <h2 className="font-bold text-base text-[#0F172A]">Mẫu xuất bản mặc định theo kênh</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Tự động ghép chân mô tả, từ khóa thương hiệu và chủ đề mỗi khi đăng video lên từng kênh
            </p>
          </div>
          <div className="space-y-4">
            {channels.map((ch) => (
              <ChannelDefaultsCard key={ch.id} ch={ch} onNotify={notify} />
            ))}
          </div>
        </div>
      )}

      {/* Tab 2: Self-learning styles (embedded) */}
      </div>
      )}

      {tab === "styles" && (
        <StylesPage embedded />
      )}

      {/* Tab 3: AI Services & Local Machine Health */}
      {tab === "advanced" && (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            saveMut.mutate();
          }}
          className="lg:col-span-7 rounded-2xl border border-[#E2E8F0] bg-white p-6 space-y-4"
        >
          <div className="flex items-center justify-between gap-2">
            <div>
              <h2 className="font-bold text-base text-[#0F172A]">Dịch vụ kết nối</h2>
              <p className="text-xs text-[#64748B] mt-0.5">
                Khóa cá nhân chỉ lưu trên máy tính và luôn được che giấu an toàn
              </p>
            </div>
            <StatusBadge tone="success" label="An toàn" />
          </div>

          <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs">
                <div className="font-bold text-[#0F172A]">Kiểm tra kết nối AI (Gemini)</div>
                <div className="text-[#64748B]">Model đang dùng: <strong>{textModel}</strong></div>
              </div>
              <LoadingButton
                size="sm"
                variant="soft"
                loading={testAiMut.isPending}
                loadingText="Đang kiểm tra..."
                icon={<RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} />}
                onClick={() => testAiMut.mutate()}
              >
                Kiểm tra kết nối AI
              </LoadingButton>
            </div>
            {aiTestResult && (
              <div
                className={`rounded-lg px-3 py-2 text-xs font-medium ${
                  aiTestResult.ok
                    ? "bg-[#DCFCE7] text-[#15803D]"
                    : "bg-[#FEE2E2] text-[#B91C1C]"
                }`}
              >
                {aiTestResult.message_vi}
              </div>
            )}
          </div>

          <div className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-xs">
                <div className="font-bold text-[#0F172A]">Kiểm tra khóa ảnh Cloudflare Workers AI</div>
                <div className="text-[#64748B]">Miễn phí — kiểm tra token chính &amp; các khóa dự phòng</div>
              </div>
              <LoadingButton
                size="sm"
                variant="soft"
                loading={testCfMut.isPending}
                loadingText="Đang kiểm tra..."
                icon={<RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} />}
                onClick={() => testCfMut.mutate()}
              >
                Kiểm tra Cloudflare
              </LoadingButton>
            </div>
            {cfTestResult && (
              <div className="space-y-1.5">
                <div
                  className={`rounded-lg px-3 py-2 text-xs font-medium ${
                    cfTestResult.ok
                      ? "bg-[#DCFCE7] text-[#15803D]"
                      : "bg-[#FEE2E2] text-[#B91C1C]"
                  }`}
                >
                  {cfTestResult.message_vi}
                </div>
                {cfTestResult.items.map((it, idx) => (
                  <div key={idx} className="text-[11px] text-[#475569] flex items-center justify-between px-1">
                    <span>
                      {it.label} (Acc ...{it.account_tail} / Token ...{it.token_tail})
                    </span>
                    <span className={it.ok ? "font-semibold text-[#15803D]" : "font-semibold text-[#B91C1C]"}>
                      {it.ok ? "Hoạt động" : `Lỗi: ${it.error}`}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div>
            <label htmlFor="img-prov" className="block text-xs font-semibold text-[#334155] mb-1.5">
              Dịch vụ tạo hình ảnh minh họa mặc định
            </label>
            <select
              id="img-prov"
              value={imageProvider}
              onChange={(e) => setImageProvider(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-white border border-[#E2E8F0] text-sm text-[#0F172A]"
            >
              <option value="">Tự động chọn dịch vụ tốt nhất</option>
              <option value="manual">Tự tải ảnh thủ công (Miễn phí $0)</option>
              <option value="cloudflare">Cloudflare AI (Miễn phí)</option>
              <option value="pollinations">Pollinations (khi đã có khóa tắt logo)</option>
              <option value="aihorde">AI Horde (Miễn phí $0, không logo)</option>
              <option value="gemini">Gemini tạo ảnh</option>
            </select>
          </div>

          <label className="flex items-start gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 cursor-pointer">
            <input
              type="checkbox"
              checked={forcePrivateUnverified}
              onChange={(e) => setForcePrivateUnverified(e.target.checked)}
              className="mt-0.5 accent-[#4F46E5]"
            />
            <span className="text-xs leading-relaxed">
              <strong className="text-[#0F172A]">Ép riêng tư với ứng dụng OAuth chưa audit (<code>FORCE_PRIVATE_UNVERIFIED</code>)</strong>
              <span className="block text-[11px] text-[#64748B] mt-0.5">
                Mặc định tắt để cho phép hẹn giờ <code>publishAt</code> trực tiếp theo chính sách YouTube API mới. Bật nếu bạn muốn khóa an toàn về <code>private</code>.
              </span>
            </span>
          </label>

          <div className="space-y-3.5 pt-2">
            {SECRET_FIELDS.map(({ key, label }) => {
              const info = data?.secrets[key];
              return (
                <div key={key}>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <label htmlFor={key} className="text-xs font-semibold text-[#334155]">
                      {label}
                    </label>
                    <StatusBadge
                      tone={info?.configured ? "success" : "neutral"}
                      label={info?.configured ? `Đã lưu ••••${info.last4}` : "Chưa nhập"}
                    />
                  </div>
                  <input
                    id={key}
                    type="password"
                    autoComplete="off"
                    value={secretsInput[key] ?? ""}
                    onChange={(e) =>
                      setSecretsInput((prev) => ({ ...prev, [key]: e.target.value }))
                    }
                    placeholder="Để trống nếu muốn giữ nguyên khóa cũ"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-sm text-[#0F172A] placeholder:text-[#94A3B8] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
                  />
                </div>
              );
            })}
          </div>

          <Accordion title="Đồng bộ Đa Kênh (TikTok · Facebook Reels · Săn Threads)">
            <div className="space-y-3 pt-1">
              <label className="flex items-start gap-2.5 rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] p-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={autoSyncMultichannel}
                  onChange={(e) => setAutoSyncMultichannel(e.target.checked)}
                  className="mt-0.5 accent-[#FF6B35]"
                />
                <span className="text-xs leading-relaxed">
                  <strong className="text-[#0F172A]">Tự động đồng bộ TikTok &amp; Facebook Reels khi đăng YouTube</strong>
                  <span className="block text-[11px] text-[#64748B] mt-0.5">
                    Chọn sẵn các kênh đã kết nối khi tạo lịch. Chỉ gửi sau khi YouTube phát hành video.
                  </span>
                </span>
              </label>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div className="sm:col-span-2">
                  <label htmlFor="mc-sync-dir" className="block text-xs font-semibold text-[#334155] mb-1">
                    Thư mục đồng bộ điện thoại (Google Drive / iCloud / Dropbox — để trống sẽ lưu tại exports_multichannel)
                  </label>
                  <input
                    id="mc-sync-dir"
                    value={multichannelSyncDir}
                    onChange={(e) => setMultichannelSyncDir(e.target.value)}
                    placeholder="VD: D:\GoogleDrive\TikTok_Reels_Queue"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>

                <div>
                  <label htmlFor="tt-mode" className="block text-xs font-semibold text-[#334155] mb-1">
                    Chế độ đẩy video TikTok
                  </label>
                  <select
                    id="tt-mode"
                    value={tiktokPostMode}
                    onChange={(e) => setTiktokPostMode(e.target.value)}
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value="inbox">Đẩy vào Hộp thư nháp ứng dụng TikTok (dễ gắn nhạc xu hướng)</option>
                    <option value="direct">Đăng TikTok ở chế độ Chỉ mình tôi</option>
                  </select>
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <label htmlFor="TIKTOK_ACCESS_TOKEN" className="text-xs font-semibold text-[#334155]">
                      Khóa kết nối TikTok
                    </label>
                    <StatusBadge
                      tone={data?.secrets.TIKTOK_ACCESS_TOKEN?.configured ? "success" : "neutral"}
                      label={
                        data?.secrets.TIKTOK_ACCESS_TOKEN?.configured
                          ? `Đã lưu ••••${data.secrets.TIKTOK_ACCESS_TOKEN.last4}`
                          : "Tùy chọn"
                      }
                    />
                  </div>
                  <input
                    id="TIKTOK_ACCESS_TOKEN"
                    type="password"
                    autoComplete="off"
                    value={secretsInput.TIKTOK_ACCESS_TOKEN ?? ""}
                    onChange={(e) =>
                      setSecretsInput((prev) => ({ ...prev, TIKTOK_ACCESS_TOKEN: e.target.value }))
                    }
                    placeholder="Để trống nếu dùng gói đồng bộ thư mục"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>

                <div>
                  <label htmlFor="fb-page-id" className="block text-xs font-semibold text-[#334155] mb-1">
                    Mã Trang (Page ID) Facebook Reels
                  </label>
                  <input
                    id="fb-page-id"
                    value={fbPageId}
                    onChange={(e) => setFbPageId(e.target.value)}
                    placeholder="VD: 102938475612345"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <label htmlFor="FB_PAGE_ACCESS_TOKEN" className="text-xs font-semibold text-[#334155]">
                      Khóa đăng Fanpage Facebook Reels
                    </label>
                    <StatusBadge
                      tone={data?.secrets.FB_PAGE_ACCESS_TOKEN?.configured ? "success" : "neutral"}
                      label={
                        data?.secrets.FB_PAGE_ACCESS_TOKEN?.configured
                          ? `Đã lưu ••••${data.secrets.FB_PAGE_ACCESS_TOKEN.last4}`
                          : "Tùy chọn"
                      }
                    />
                  </div>
                  <input
                    id="FB_PAGE_ACCESS_TOKEN"
                    type="password"
                    autoComplete="off"
                    value={secretsInput.FB_PAGE_ACCESS_TOKEN ?? ""}
                    onChange={(e) =>
                      setSecretsInput((prev) => ({ ...prev, FB_PAGE_ACCESS_TOKEN: e.target.value }))
                    }
                    placeholder="Page Access Token có quyền đăng Reels"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <label htmlFor="MULTICHANNEL_WEBHOOK_URL" className="text-xs font-semibold text-[#334155]">
                      Webhook tự động hóa (Make / n8n)
                    </label>
                    <StatusBadge
                      tone={data?.secrets.MULTICHANNEL_WEBHOOK_URL?.configured ? "success" : "neutral"}
                      label={
                        data?.secrets.MULTICHANNEL_WEBHOOK_URL?.configured
                          ? `Đã lưu ••••${data.secrets.MULTICHANNEL_WEBHOOK_URL.last4}`
                          : "Tùy chọn"
                      }
                    />
                  </div>
                  <input
                    id="MULTICHANNEL_WEBHOOK_URL"
                    type="password"
                    autoComplete="off"
                    value={secretsInput.MULTICHANNEL_WEBHOOK_URL ?? ""}
                    onChange={(e) =>
                      setSecretsInput((prev) => ({ ...prev, MULTICHANNEL_WEBHOOK_URL: e.target.value }))
                    }
                    placeholder="https://hook.make.com/..."
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>

                <div>
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <label htmlFor="APIFY_API_TOKEN" className="text-xs font-semibold text-[#334155]">
                      Khóa tìm kiếm Threads theo từ khóa (Apify)
                    </label>
                    <StatusBadge
                      tone={data?.secrets.APIFY_API_TOKEN?.configured ? "success" : "neutral"}
                      label={
                        data?.secrets.APIFY_API_TOKEN?.configured
                          ? `Đã lưu ••••${data.secrets.APIFY_API_TOKEN.last4}`
                          : "Tùy chọn"
                      }
                    />
                  </div>
                  <input
                    id="APIFY_API_TOKEN"
                    type="password"
                    autoComplete="off"
                    value={secretsInput.APIFY_API_TOKEN ?? ""}
                    onChange={(e) =>
                      setSecretsInput((prev) => ({ ...prev, APIFY_API_TOKEN: e.target.value }))
                    }
                    placeholder="Tiện ích Chrome 1-Click không cần khóa này"
                    className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                  />
                </div>
              </div>
            </div>
          </Accordion>

          <Accordion title="Tùy chọn nâng cao (mặc định không cần chỉnh)">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
              <div>
                <label htmlFor="cf-acc" className="block text-xs font-semibold text-[#334155] mb-1">
                  Mã tài khoản Cloudflare
                </label>
                <input
                  id="cf-acc"
                  value={cfAccount}
                  onChange={(e) => setCfAccount(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-mono text-[#0F172A]"
                />
              </div>
              <div>
                <label htmlFor="gemini-model" className="block text-xs font-semibold text-[#334155] mb-1">
                  Phiên bản Gemini viết kịch bản
                </label>
                <input
                  id="gemini-model"
                  value={textModel}
                  onChange={(e) => setTextModel(e.target.value)}
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-mono text-[#0F172A]"
                />
              </div>
              <div>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <label htmlFor="YOUTUBE_API_KEY" className="text-xs font-semibold text-[#334155]">
                    Khóa YouTube Data API (Radar)
                  </label>
                  <StatusBadge
                    tone={data?.secrets.YOUTUBE_API_KEY?.configured ? "success" : "neutral"}
                    label={
                      data?.secrets.YOUTUBE_API_KEY?.configured
                        ? `Đã lưu ••••${data.secrets.YOUTUBE_API_KEY.last4}`
                        : "Tùy chọn"
                    }
                  />
                </div>
                <input
                  id="YOUTUBE_API_KEY"
                  type="password"
                  autoComplete="off"
                  value={secretsInput.YOUTUBE_API_KEY ?? ""}
                  onChange={(e) =>
                    setSecretsInput((prev) => ({ ...prev, YOUTUBE_API_KEY: e.target.value }))
                  }
                  placeholder="Để trống nếu dùng kênh OAuth đã kết nối"
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                />
              </div>
              <div>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <label htmlFor="POLLINATIONS_API_KEY" className="text-xs font-semibold text-[#334155]">
                    Khóa Pollinations tắt logo (miễn phí)
                  </label>
                  <StatusBadge
                    tone={data?.secrets.POLLINATIONS_API_KEY?.configured ? "success" : "neutral"}
                    label={
                      data?.secrets.POLLINATIONS_API_KEY?.configured
                        ? `Đã lưu ••••${data.secrets.POLLINATIONS_API_KEY.last4}`
                        : "Tùy chọn"
                    }
                  />
                </div>
                <input
                  id="POLLINATIONS_API_KEY"
                  type="password"
                  autoComplete="off"
                  value={secretsInput.POLLINATIONS_API_KEY ?? ""}
                  onChange={(e) =>
                    setSecretsInput((prev) => ({ ...prev, POLLINATIONS_API_KEY: e.target.value }))
                  }
                  placeholder="Để trống sẽ tự bỏ qua Pollinations để tránh logo"
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                />
              </div>
              <div>
                <div className="flex items-center justify-between gap-2 mb-1">
                  <label htmlFor="AI_HORDE_API_KEY" className="text-xs font-semibold text-[#334155]">
                    Khóa AI Horde tăng tốc (tùy chọn)
                  </label>
                  <StatusBadge
                    tone={data?.secrets.AI_HORDE_API_KEY?.configured ? "success" : "neutral"}
                    label={
                      data?.secrets.AI_HORDE_API_KEY?.configured
                        ? `Đã lưu ••••${data.secrets.AI_HORDE_API_KEY.last4}`
                        : "Mặc định $0"
                    }
                  />
                </div>
                <input
                  id="AI_HORDE_API_KEY"
                  type="password"
                  autoComplete="off"
                  value={secretsInput.AI_HORDE_API_KEY ?? ""}
                  onChange={(e) =>
                    setSecretsInput((prev) => ({ ...prev, AI_HORDE_API_KEY: e.target.value }))
                  }
                  placeholder="Để trống vẫn dùng được mạng GPU miễn phí không logo"
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                />
              </div>
              <div className="sm:col-span-2">
                <div className="flex items-center justify-between gap-2 mb-1">
                  <label htmlFor="CLOUDFLARE_BACKUP_ACCOUNTS" className="text-xs font-semibold text-[#334155]">
                    Tài khoản Cloudflare phụ (xoay vòng miễn phí, dạng id:token)
                  </label>
                  <StatusBadge
                    tone={data?.secrets.CLOUDFLARE_BACKUP_ACCOUNTS?.configured ? "success" : "neutral"}
                    label={
                      data?.secrets.CLOUDFLARE_BACKUP_ACCOUNTS?.configured
                        ? `Đã lưu ••••${data.secrets.CLOUDFLARE_BACKUP_ACCOUNTS.last4}`
                        : "Tùy chọn"
                    }
                  />
                </div>
                <input
                  id="CLOUDFLARE_BACKUP_ACCOUNTS"
                  type="password"
                  autoComplete="off"
                  value={secretsInput.CLOUDFLARE_BACKUP_ACCOUNTS ?? ""}
                  onChange={(e) =>
                    setSecretsInput((prev) => ({ ...prev, CLOUDFLARE_BACKUP_ACCOUNTS: e.target.value }))
                  }
                  placeholder="account_id_1:token_1, account_id_2:token_2"
                  className="w-full px-3 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                />
              </div>
            </div>
          </Accordion>
        </form>

        {/* Right: 3 Simple Computer Status Lamps */}
        <div className="lg:col-span-5 rounded-2xl border border-[#E2E8F0] bg-white p-6 space-y-4">
          <div>
            <h2 className="font-bold text-base text-[#0F172A]">Tình trạng máy tính</h2>
            <p className="text-xs text-[#64748B] mt-0.5">
              Kiểm tra nhanh các thành phần cần thiết để xuất video trên máy
            </p>
          </div>

          <div className="space-y-3">
            {[
              {
                label: "Bộ dựng video trên máy",
                ok: diag?.ffmpeg.available,
                desc: diag?.ffmpeg.available
                  ? "Sẵn sàng ghép ảnh, âm thanh và xuất video"
                  : "Chưa tìm thấy công cụ dựng video trên máy",
              },
              {
                label: "Tăng tốc bằng card đồ họa",
                ok: diag?.nvenc.available,
                desc: diag?.nvenc.available
                  ? "Đã bật tăng tốc xuất video nhanh hơn"
                  : "Sẽ tự động dùng chế độ xử lý tiêu chuẩn",
              },
              {
                label: "Tạo ảnh miễn phí",
                ok: Boolean(
                  (data?.secrets.CLOUDFLARE_API_TOKEN?.configured && data?.config.CLOUDFLARE_ACCOUNT_ID) ||
                    imageProvider === "manual"
                ),
                desc:
                  data?.secrets.CLOUDFLARE_API_TOKEN?.configured && data?.config.CLOUDFLARE_ACCOUNT_ID
                    ? "Đã sẵn sàng tạo ảnh tự động miễn phí"
                    : "Chưa nhập khóa Cloudflare (vẫn tải mô tả .txt làm thủ công được)",
              },
            ].map((item) => (
              <div
                key={item.label}
                className="rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] p-4 flex items-start gap-3"
              >
                {item.ok ? (
                  <CheckCircle2 className="w-5 h-5 text-[#15803D] shrink-0 mt-0.5" strokeWidth={1.75} />
                ) : (
                  <XCircle className="w-5 h-5 text-[#94A3B8] shrink-0 mt-0.5" strokeWidth={1.75} />
                )}
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-[#0F172A]">{item.label}</div>
                  <div className="text-xs text-[#64748B] mt-0.5">{item.desc}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
      )}

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}
