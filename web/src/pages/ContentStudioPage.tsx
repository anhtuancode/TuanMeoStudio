import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  CopyPlus,
  Loader2,
  Play,
  RotateCcw,
  ShieldAlert,
  Sparkles,
} from "lucide-react";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { LoadingButton } from "../components/LoadingUI";
import { ToastStack, useToast } from "../components/Toast";
import { sortStylesByPriority } from "../lib/styleMeta";
import type { DuplicateCheckResponse, HookSeed, JobRecord, SequelSeed } from "../types";

type SkillCategory = "all" | "stickman" | "whiteboard" | "mystery" | "comedy" | "threads";

const SKILL_FILTERS: { id: SkillCategory; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "stickman", label: "Người que 2D" },
  { id: "whiteboard", label: "Bảng trắng" },
  { id: "mystery", label: "Bí ẩn" },
  { id: "comedy", label: "Hài nhanh" },
  { id: "threads", label: "Threads + Game" },
];

interface SkillCardDef {
  id: string;
  title: string;
  tag: string;
  category: Exclude<SkillCategory, "all">;
  recommended?: boolean;
  isThreads?: boolean;
  thumb?: string;
  gradient: string;
  accentDot: string;
}

const SKILL_CARDS: SkillCardDef[] = [
  {
    id: "",
    title: "Tự chọn phù hợp nhất",
    tag: "Khớp thông minh",
    category: "stickman",
    recommended: true,
    gradient: "from-[#3B2647] via-[#1C2135] to-[#3B2318]",
    accentDot: "#FF6B35",
  },
  {
    id: "psych_explainer",
    title: "Người que kể chuyện",
    tag: "Gần gũi",
    category: "stickman",
    thumb: "/style-thumbs/stickman_2d_on_3d.jpg",
    gradient: "from-[#2C2119] via-[#1D2230] to-[#171A24]",
    accentDot: "#F59E0B",
  },
  {
    id: "skill_whiteboard_explainer",
    title: "Bảng trắng giải thích",
    tag: "Trực quan",
    category: "whiteboard",
    gradient: "from-[#E5E7EB] via-[#CBD5E1] to-[#94A3B8]",
    accentDot: "#0EA5E9",
  },
  {
    id: "mystery_case",
    title: "Bí ẩn đêm khuya",
    tag: "Kịch tính",
    category: "mystery",
    gradient: "from-[#0F172A] via-[#1E293B] to-[#312E81]",
    accentDot: "#6366F1",
  },
  {
    id: "fast_mythbuster",
    title: "Hài chia màn hình",
    tag: "Nhịp nhanh",
    category: "comedy",
    gradient: "from-[#431407] via-[#7C2D12] to-[#1E1B4B]",
    accentDot: "#FB923C",
  },
  {
    id: "__threads__",
    title: "Threads + Gameplay",
    tag: "Dạng thẻ viral",
    category: "threads",
    isThreads: true,
    gradient: "from-[#0F2942] via-[#1E1B4B] to-[#3B0764]",
    accentDot: "#38BDF8",
  },
];

const QUICK_IDEAS = [
  {
    short: "Vì sao càng lớn thời gian càng nhanh",
    text: "Vì sao càng lớn tuổi ta lại có cảm giác một năm trôi qua nhanh gấp đôi hồi nhỏ?",
  },
  {
    short: "Mẹo 3 giây hết suy nghĩ lúc 2 giờ sáng",
    text: "Mẹo tâm lý 3 giây giúp não ngừng suy nghĩ miên man khi trằn trọc lúc 2 giờ sáng.",
  },
  {
    short: "48 tiếng không ngủ cơ thể ra sao",
    text: "Điều gì thực sự xảy ra với não bộ nếu bạn thức trắng 48 tiếng liên tục?",
  },
];

export default function ContentStudioPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { toasts, showToast, dismiss } = useToast(3500);

  const stylesQuery = useQuery({ queryKey: ["styles"], queryFn: api.listStyles });
  const imgStatusQ = useQuery({
    queryKey: ["image-auto-status"],
    queryFn: api.getImageAutoStatus,
    staleTime: 60_000,
  });
  const navState = location.state as { sequelSeed?: SequelSeed; hookSeed?: HookSeed } | null;
  const sequelSeed = navState?.sequelSeed;
  const hookSeed = navState?.hookSeed;

  const [idea, setIdea] = useState("");
  const [slug, setSlug] = useState("");
  const [style, setStyle] = useState("");
  const [duration, setDuration] = useState(45);
  const [autoProduce, setAutoProduce] = useState(false);
  const [directorSkill, setDirectorSkill] = useState("");
  const [skillFilter, setSkillFilter] = useState<SkillCategory>("all");
  const [activeJob, setActiveJob] = useState<JobRecord | null>(null);
  const [createdSlug, setCreatedSlug] = useState<string | null>(null);
  const createdSlugRef = useRef<string | null>(null);
  createdSlugRef.current = createdSlug;
  const [dupCheck, setDupCheck] = useState<DuplicateCheckResponse | null>(null);

  useEffect(() => {
    const text = idea.trim();
    if (text.length < 8) {
      setDupCheck(null);
      return;
    }
    let cancelled = false;
    const timer = window.setTimeout(async () => {
      try {
        const res = await api.checkDuplicateIdea(text, sequelSeed?.source_slug);
        if (!cancelled) setDupCheck(res);
      } catch {
        if (!cancelled) setDupCheck(null);
      }
    }, 450);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [idea, sequelSeed?.source_slug]);

  useEffect(() => {
    if (sequelSeed) {
      setIdea(sequelSeed.idea_seed || "");
      if (sequelSeed.suggested_style) setStyle(sequelSeed.suggested_style);
      if (sequelSeed.suggested_slug) setSlug(sequelSeed.suggested_slug);
    }
  }, [sequelSeed]);

  useEffect(() => {
    if (hookSeed) {
      setIdea(`Áp dụng kiểu mở đầu cuốn hút: "${hookSeed.hook_text}"\nChủ đề mới của tôi: `);
      if (hookSeed.style_ref && hookSeed.style_ref !== "unknown") {
        setStyle(hookSeed.style_ref);
      }
    }
  }, [hookSeed]);

  const activeJobId = activeJob?.id;
  const activeJobStatus = activeJob?.status;
  useEffect(() => {
    if (!activeJobId) return;
    if (activeJobStatus !== "QUEUED" && activeJobStatus !== "RUNNING" && activeJobStatus !== "PENDING") {
      return;
    }
    let cancelled = false;
    let timer: number | undefined;
    const poll = async () => {
      try {
        const { job } = await api.getJob(activeJobId);
        if (cancelled) return;
        setActiveJob(job);
        if (job.status === "QUEUED" || job.status === "RUNNING" || job.status === "PENDING") {
          timer = window.setTimeout(poll, 1200);
        } else {
          qc.invalidateQueries({ queryKey: ["jobs"] });
          qc.invalidateQueries({ queryKey: ["projects"] });
          if (job.status === "COMPLETED" || job.status === "SUCCEEDED") {
            const targetSlug = job.project_slug || createdSlugRef.current;
            if (targetSlug) {
              navigate(`/projects/${encodeURIComponent(targetSlug)}?step=analysis`);
              return;
            }
            showToast("Đã tạo kịch bản xong!");
          } else {
            showToast(job.user_message_vi || "Chưa tạo được kịch bản.", "error");
          }
        }
      } catch {
        if (!cancelled) timer = window.setTimeout(poll, 1800);
      }
    };
    timer = window.setTimeout(poll, 900);
    return () => {
      cancelled = true;
      if (timer) window.clearTimeout(timer);
    };
  }, [activeJobId, activeJobStatus, qc, showToast, navigate]);

  const styles = sortStylesByPriority(stylesQuery.data?.styles ?? []);
  const selectedStyle = style || styles[0]?.name || "";

  const genMut = useMutation({
    mutationFn: () =>
      api.generateProject({
        idea: idea.trim(),
        style: selectedStyle,
        slug: slug.trim() || undefined,
        lang: "vi",
        duration,
        director_mix: false,
        director_skill: selectedStyle === "stickman_2d_on_3d" ? directorSkill || undefined : undefined,
        auto_produce: autoProduce,
        image_provider: null,
        max_project_cost: 0,
      }),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      const targetSlug = res.slug || res.job.project_slug || null;
      setActiveJob(res.job);
      setCreatedSlug(targetSlug);
    },
    onError: (err) => {
      setActiveJob(null);
      showToast(`Chưa tạo được kịch bản: ${(err as Error).message}`, "error");
    },
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!idea.trim()) {
      showToast("Bạn hãy nhập ý tưởng câu chuyện trước khi tạo nhé.", "error");
      return;
    }
    setActiveJob(null);
    setCreatedSlug(null);
    genMut.mutate();
  };

  const isJobRunning =
    activeJob?.status === "QUEUED" || activeJob?.status === "RUNNING" || activeJob?.status === "PENDING";
  const isJobDone = activeJob?.status === "COMPLETED" || activeJob?.status === "SUCCEEDED";
  const isJobFailed =
    activeJob?.status === "FAILED" || activeJob?.status === "INTERRUPTED" || activeJob?.status === "CANCELLED";

  const visibleSkills =
    skillFilter === "all"
      ? SKILL_CARDS
      : SKILL_CARDS.filter((card) => card.id === "" || card.category === skillFilter);

  return (
    <form onSubmit={handleSubmit} className="space-y-6 pb-8">
      {/* Subtle alerts if needed */}
      {imgStatusQ.data && !imgStatusQ.data.cloudflare_configured && (
        <div className="rounded-2xl border border-[var(--studio-warning)]/30 bg-[var(--studio-warning-soft)] px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-[13px] text-[var(--studio-warning)]">
          <div className="flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={1.85} />
            <span>{imgStatusQ.data.recommendation_vi}</span>
          </div>
          <Link to="/settings" className="font-semibold underline underline-offset-2 whitespace-nowrap">
            Mở Cài đặt →
          </Link>
        </div>
      )}

      {sequelSeed && (
        <div className="rounded-2xl border border-[var(--studio-success)]/30 bg-[var(--studio-success-soft)] p-4 text-[13px] text-[var(--studio-success)] flex items-start gap-2.5">
          <CopyPlus className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={2} />
          <div>
            <div className="font-bold">
              Đang tạo Phần {sequelSeed.part_number} nối tiếp: {sequelSeed.source_title}
            </div>
            <div className="mt-0.5 opacity-90">
              Đã giữ nguyên phong cách và {sequelSeed.characters_count} nhân vật từ phần trước.
            </div>
          </div>
        </div>
      )}

      {hookSeed && (
        <div className="rounded-2xl border border-[var(--studio-accent-border)] bg-[var(--studio-accent-soft)] p-4 text-[13px] text-[var(--studio-accent)] flex items-start gap-2.5">
          <Sparkles className="w-4 h-4 shrink-0 mt-0.5" strokeWidth={2} />
          <div>
            <div className="font-bold">
              Áp dụng mẫu mở đầu thu hút ({hookSeed.views.toLocaleString("vi-VN")} lượt xem · giữ chân {hookSeed.avg_view_percentage}%)
            </div>
            <div className="mt-0.5 opacity-90">Điền chủ đề mới ngay bên dưới để bắt đầu.</div>
          </div>
        </div>
      )}

      {isJobRunning && activeJob && (
        <div
          role="status"
          className="rounded-2xl border border-[var(--studio-accent-border)] bg-[var(--studio-accent-soft)] px-5 py-4 text-[14px] text-[var(--studio-title)] space-y-2.5"
        >
          <div className="flex items-center justify-between gap-2 font-semibold">
            <div className="flex items-center gap-2.5">
              <Loader2 className="w-4 h-4 text-[var(--studio-accent)] motion-safe:animate-spin shrink-0" strokeWidth={2.2} />
              <span>Đang viết kịch bản &amp; chia cảnh...</span>
            </div>
            <span className="text-[13px] font-bold text-[var(--studio-accent)] tabular-nums">
              {Math.max(8, activeJob.progress_pct)}%
            </span>
          </div>
          <div className="w-full h-1.5 rounded-full bg-[var(--studio-surface-2)] overflow-hidden">
            <div
              className="h-full rounded-full bg-[var(--studio-accent)] transition-all duration-300"
              style={{ width: `${Math.max(10, activeJob.progress_pct)}%` }}
            />
          </div>
        </div>
      )}

      {isJobDone && (
        <div
          role="status"
          className="rounded-2xl border border-[var(--studio-success)]/30 bg-[var(--studio-success-soft)] px-4 py-3.5 text-[14px] text-[var(--studio-success)] flex flex-wrap items-center justify-between gap-3"
        >
          <div className="flex items-center gap-2 font-semibold">
            <CheckCircle2 className="w-4 h-4 shrink-0" strokeWidth={2} />
            <span>Đã tạo kịch bản xong!</span>
          </div>
          {createdSlug && (
            <Link
              to={`/projects/${encodeURIComponent(createdSlug)}`}
              className="studio-btn-primary px-3.5 py-2 rounded-xl text-[13px] font-semibold"
            >
              Mở chỉnh sửa ngay →
            </Link>
          )}
        </div>
      )}

      {isJobFailed && activeJob && (
        <div
          role="alert"
          className="rounded-2xl border border-[var(--studio-danger)]/35 bg-[var(--studio-danger-soft)] px-4 py-3.5 text-[13.5px] text-[var(--studio-title)] space-y-2.5"
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-2.5 min-w-0">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-[var(--studio-danger)]" strokeWidth={2} />
              <div className="space-y-0.5">
                <div className="font-semibold">
                  {activeJob.user_message_vi || "Chưa tạo được kịch bản video."}
                </div>
                {activeJob.suggested_action && (
                  <div className="text-[13px] text-[var(--studio-muted)]">{activeJob.suggested_action}</div>
                )}
              </div>
            </div>
            <LoadingButton
              size="sm"
              variant="danger"
              loading={genMut.isPending}
              loadingText="Đang thử lại..."
              icon={<RotateCcw className="w-3.5 h-3.5" strokeWidth={2} />}
              onClick={() => {
                setActiveJob(null);
                setCreatedSlug(null);
                genMut.mutate();
              }}
            >
              Thử lại
            </LoadingButton>
          </div>
          {(activeJob.error || activeJob.logs) && (
            <Accordion title="Xem chi tiết kỹ thuật">
              <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-[var(--studio-muted)] max-h-36 overflow-y-auto">
                {[activeJob.error, activeJob.logs].filter(Boolean).join("\n\n")}
              </pre>
            </Accordion>
          )}
        </div>
      )}

      {/* Block 1 — Centered Idea Card */}
      <section className="studio-card p-6 sm:p-7 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-[22px] sm:text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
            Hôm nay bạn muốn kể câu chuyện gì?
          </h1>
          <span className="text-[12.5px] font-medium text-[var(--studio-muted)] px-2.5 py-1 rounded-full bg-[var(--studio-surface-2)] border border-[var(--studio-border)]">
            Video dọc 9:16
          </span>
        </div>

        <textarea
          id="idea"
          required
          rows={4}
          value={idea}
          onChange={(e) => setIdea(e.target.value)}
          placeholder="Nhập 1–2 câu ý tưởng hoặc dán hẳn bài viết / kịch bản thô của bạn..."
          className="studio-input w-full px-4 py-3.5 text-[15px] leading-relaxed resize-y"
        />

        {dupCheck && dupCheck.has_warning && (
          <div
            role="status"
            className={`rounded-xl border px-3.5 py-2.5 text-[13px] space-y-1.5 ${
              dupCheck.has_high_duplicate
                ? "bg-[var(--studio-danger-soft)] border-[var(--studio-danger)]/35 text-[var(--studio-danger)]"
                : "bg-[var(--studio-warning-soft)] border-[var(--studio-warning)]/35 text-[var(--studio-warning)]"
            }`}
          >
            <div className="flex items-center gap-1.5 font-semibold">
              <ShieldAlert className="w-4 h-4 shrink-0" strokeWidth={2} />
              <span>
                {dupCheck.has_high_duplicate
                  ? "Ý tưởng này khá giống một video đã có trong kho!"
                  : "Có video gần giống — bạn có thể đổi góc kể hoặc làm Phần 2:"}
              </span>
            </div>
            <div className="space-y-1">
              {dupCheck.matches
                .filter((m) => m.severity === "high" || m.severity === "warning")
                .slice(0, 3)
                .map((m) => (
                  <div key={`${m.source}-${m.slug}`} className="flex items-center justify-between gap-2">
                    <Link
                      to={`/projects/${encodeURIComponent(m.slug)}`}
                      className="underline hover:opacity-80 truncate"
                    >
                      {m.title}
                    </Link>
                    <span className="shrink-0 tabular-nums font-semibold">Giống {m.similarity_pct}%</span>
                  </div>
                ))}
            </div>
          </div>
        )}

        {/* Quick Idea Chips (left) + Duration Selector (right) */}
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <div className="flex flex-wrap items-center gap-2">
            {QUICK_IDEAS.map((item, idx) => (
              <button
                key={idx}
                type="button"
                onClick={() => setIdea(item.text)}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[var(--studio-surface-2)] hover:bg-[var(--studio-surface-hover)] border border-[var(--studio-border)] text-[12.5px] font-medium text-[var(--studio-text)] hover:text-[var(--studio-title)] transition-colors cursor-pointer"
              >
                <Sparkles className="w-3 h-3 text-[var(--studio-accent)] shrink-0" strokeWidth={2} />
                <span>{item.short}</span>
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="inline-flex items-center gap-1 p-1 rounded-xl bg-[var(--studio-input)] border border-[var(--studio-border)]">
              <button
                type="button"
                onClick={() => setAutoProduce(false)}
                className={`px-3 py-1.5 rounded-lg text-[12.5px] font-semibold transition-all cursor-pointer ${
                  !autoProduce
                    ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)] border border-[var(--studio-border-strong)]"
                    : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                }`}
              >
                Duyệt từng bước
              </button>
              <button
                type="button"
                onClick={() => setAutoProduce(true)}
                className={`px-3 py-1.5 rounded-lg text-[12.5px] font-semibold transition-all cursor-pointer ${
                  autoProduce
                    ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] border border-[var(--studio-accent-border)]"
                    : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                }`}
              >
                Tự động A → Z
              </button>
            </div>

            <div className="inline-flex items-center gap-1 p-1 rounded-xl bg-[var(--studio-input)] border border-[var(--studio-border)]">
              {[30, 45, 60].map((sec) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => setDuration(sec)}
                  className={`px-3 py-1.5 rounded-lg text-[13px] font-semibold transition-all cursor-pointer ${
                    duration === sec
                      ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)] border border-[var(--studio-border-strong)]"
                      : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                  }`}
                >
                  {sec} giây
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Block 2 — Visual 9:16 Skill Library */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">Chọn kiểu dựng video</h2>
          <div className="flex flex-wrap items-center gap-1.5">
            {SKILL_FILTERS.map((f) => {
              const active = skillFilter === f.id;
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setSkillFilter(f.id)}
                  className={`px-3.5 py-1.5 rounded-full text-[13px] font-medium transition-colors cursor-pointer ${
                    active
                      ? "bg-[var(--studio-title)] text-[var(--studio-bg)] font-semibold"
                      : "bg-[var(--studio-surface)] border border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                  }`}
                >
                  {f.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
          {visibleSkills.map((card) => {
            const active = !card.isThreads && directorSkill === card.id;
            return (
              <button
                key={card.id || "auto"}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  if (card.isThreads) {
                    navigate("/threads");
                    return;
                  }
                  setDirectorSkill(card.id);
                }}
                className={`group relative text-left rounded-2xl overflow-hidden border-2 transition-all cursor-pointer bg-[var(--studio-surface)] ${
                  active
                    ? "border-[var(--studio-accent)] shadow-[var(--studio-accent-glow)]"
                    : "border-[var(--studio-border)] hover:border-[var(--studio-border-strong)]"
                }`}
              >
                {/* 9:16 Preview Area */}
                <div className={`relative aspect-[9/16] w-full overflow-hidden bg-gradient-to-br ${card.gradient}`}>
                  {card.thumb ? (
                    <img
                      src={card.thumb}
                      alt={card.title}
                      className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
                    />
                  ) : (
                    <div className="w-full h-full flex flex-col items-center justify-center p-4 text-center">
                      <span
                        className="w-12 h-12 rounded-2xl grid place-items-center mb-3 shadow-lg"
                        style={{ backgroundColor: `${card.accentDot}26`, border: `1px solid ${card.accentDot}66` }}
                      >
                        <Sparkles className="w-5 h-5" style={{ color: card.accentDot }} />
                      </span>
                      <span
                        className={`text-[12px] font-semibold leading-snug ${
                          card.category === "whiteboard" ? "text-[#1E293B]" : "text-white/85"
                        }`}
                      >
                        {card.title}
                      </span>
                    </div>
                  )}

                  {/* Gradient overlay for bottom text legibility */}
                  <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-black/85 via-black/45 to-transparent" />

                  {card.recommended && (
                    <span className="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-full bg-[var(--studio-accent)] text-white text-[11px] font-semibold shadow">
                      Khuyên dùng
                    </span>
                  )}

                  {/* Subtle hover Play icon */}
                  <span
                    className="absolute inset-0 grid place-items-center opacity-0 group-hover:opacity-100 transition-opacity"
                    aria-hidden="true"
                  >
                    <span className="w-10 h-10 rounded-full bg-black/55 backdrop-blur-sm border border-white/25 grid place-items-center text-white">
                      <Play className="w-4 h-4 fill-white ml-0.5" />
                    </span>
                  </span>

                  {/* Card caption */}
                  <div className="absolute inset-x-0 bottom-0 p-3">
                    <div className="text-[13.5px] font-semibold text-white leading-snug">{card.title}</div>
                    <div
                      className="text-[12px] font-medium mt-0.5"
                      style={{ color: active ? "#FF9E75" : "#CBD5E1" }}
                    >
                      {card.tag}
                    </div>
                  </div>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* Bottom Right — Single Vibrant Orange CTA */}
      <div className="flex items-center justify-end pt-2">
        <LoadingButton
          type="submit"
          loading={genMut.isPending || isJobRunning}
          loadingText="Đang viết kịch bản..."
          disabled={!selectedStyle}
          className="px-6 py-3 text-[15px] rounded-2xl"
        >
          <span className="inline-flex items-center gap-2">
            {autoProduce ? "Chạy tự động A → Z" : "Tạo kịch bản ngay"}
            <ArrowRight className="w-4 h-4" strokeWidth={2.2} />
          </span>
        </LoadingButton>
      </div>

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </form>
  );
}
