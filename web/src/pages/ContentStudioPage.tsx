import {VoicePanel, type Profile} from "../components/VoiceStudio";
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
import { useSkillHelp } from "../components/SkillHelp";
import { SkillPicker } from "../components/StudioSkills";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { LoadingButton } from "../components/LoadingUI";
import { ToastStack, useToast } from "../components/Toast";
import { sortStylesByPriority } from "../lib/styleMeta";
import type { DuplicateCheckResponse, HookSeed, JobRecord, SequelSeed } from "../types";

type SkillCategory = "all" | "stickman" | "3d";
import {catalog} from "../../../remotion/src/stage3d/catalog";
const CAFE = "que-cafe-2d-on-3d";
const MULTI = "que-multi-topic";

const SKILL_FILTERS: { id: SkillCategory; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "stickman", label: "Người que" },
  { id: "3d", label: "Skill 3D" },
];

interface SkillCardDef {
  id: string;
  title: string;
  tag: string;
  category: Exclude<SkillCategory, "all">;
  recommended?: boolean;
  thumb?: string;
  gradient: string;
  accentDot: string;
}

const SKILL_CARDS: SkillCardDef[] = [
  {
    id: "",
    title: "Người que",
    tag: "2D · Đa chủ đề · 0đ",
    category: "stickman",
    recommended: true,
    thumb: "/style-thumbs/stickman_2d_on_3d.jpg?v=2",
    gradient: "from-[#171F32] via-[#121724] to-[#2B1912]",
    accentDot: "#FF6B35",
  },
  {
    id: CAFE,
    title: "Quán cà phê",
    tag: "Mua 2 tặng 1 · 0đ",
    category: "3d",
    thumb: "/style-thumbs/que-cafe.jpg?v=2",
    gradient: "from-[#573326] to-[#1a3630]",
    accentDot: "#F97316",
  },
  {
    id: MULTI, title: "3D đa chủ đề", tag: "Theo kịch bản · 0đ", category: "3d",
    thumb: "/style-thumbs/multi-topic.jpg", gradient: "from-[#17304a] to-[#285b6b]", accentDot: "#23998b",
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
  const health = useQuery({queryKey: ['health'], queryFn: api.getHealth}).data;
  const imgStatusQ = useQuery({
    queryKey: ["image-auto-status"],
    queryFn: api.getImageAutoStatus,
    staleTime: 60_000,
  });
  const navState = location.state as { sequelSeed?: SequelSeed; hookSeed?: HookSeed } | null;
  const sequelSeed = navState?.sequelSeed;
  const hookSeed = navState?.hookSeed;

  const survivalMode = new URLSearchParams(location.search).get("skill")==="survival";
  const skillId = survivalMode?"survival":"shorts";
  const help=useSkillHelp(skillId);
  const draftKey = survivalMode?"studio.draft.survival":"studio.draft.shorts";
  const [idea, setIdea] = useState(()=>sessionStorage.getItem(draftKey)??"");
  const [slug, setSlug] = useState("");
  useEffect(()=>{sessionStorage.setItem(draftKey,idea)},[draftKey,idea]);
  const [style, setStyle] = useState("");
  const [duration, setDuration] = useState(45);
  const [longMinutes, setLongMinutes] = useState(survivalMode?10:0);
  const long = longMinutes > 0;
  const [reading,setReading] = useState<Profile|null>(()=>JSON.parse(sessionStorage.getItem("voice.survival")||"null"));
  const [local2d, setLocal2d] = useState(false);
  const [locked2d, setLocked2d] = useState(false);
  const [office2d, setOffice2d] = useState(false);
  const [topic2d, setTopic2d] = useState("auto");
  const [autoProduce, setAutoProduce] = useState(false);
  const [directorSkill, setDirectorSkill] = useState(() => {
    const d = new URLSearchParams(location.search).get("director");
    return d === CAFE || d === MULTI ? d : "";
  });
  const cafe = directorSkill === CAFE;
  const multi = directorSkill === MULTI;
  const is3d = cafe || multi;
  const [character,setCharacter] = useState<number|undefined>();
  const [reference,setReference]=useState("");
  const [references,setReferences]=useState<{id:string;name:string}[]>([]);
  useEffect(()=>{fetch('/api/director/references').then(r=>r.json()).then(setReferences).catch(()=>setReferences([]));},[]);
  const [skillFilter, setSkillFilter] = useState<SkillCategory>("all");
  const [activeJob, setActiveJob] = useState<JobRecord | null>(null);
  useEffect(() => {
    if(!survivalMode)return;
    const id = sessionStorage.getItem('survivalJob');
    if (id) api.getJob(id).then(({job}) => {
      if (['RUNNING','PENDING','QUEUED'].includes(job.status)) {
        setLongMinutes(Number(job.params.duration)/60);
        setIdea(String(job.params.idea));
        setActiveJob(job);
      }
    }).catch(() => sessionStorage.removeItem('survivalJob'));
  }, []);
  const [createdSlug, setCreatedSlug] = useState<string | null>(null);
  const createdSlugRef = useRef<string | null>(null);
  createdSlugRef.current = createdSlug;
  const [dupCheck, setDupCheck] = useState<DuplicateCheckResponse | null>(null);

  useEffect(() => {
    const text = idea.trim();
    if (long || text.length < 8) {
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
  }, [idea, sequelSeed?.source_slug, long]);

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
          if (job.params?.survival) sessionStorage.removeItem('survivalJob');
          qc.invalidateQueries({ queryKey: ["jobs"] });
          qc.invalidateQueries({ queryKey: ["projects"] });
          if (job.status === "COMPLETED" || job.status === "SUCCEEDED") {
            const targetSlug = job.project_slug || createdSlugRef.current;
            if (targetSlug) {
              const goReview = job.stage === "render" || job.stage === "full_auto" || job.kind === "full_auto";
              navigate(`/projects/${encodeURIComponent(targetSlug)}?step=${goReview ? "review" : "analysis"}`);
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
    mutationFn: async () => {
      if (long) return api.generateSurvival({voice_profile:reading,idea: idea.trim(), slug: slug.trim() || undefined, duration: 60 * longMinutes, auto_produce: autoProduce});
      if (is3d && !(await api.getHealth())[multi ? "stage3d" : "cafe_3d"]) {
        throw new Error("Mở lại Studio để nạp bộ dựng 3D mới.");
      }
      return api.generateProject({
        idea: idea.trim(),
        style: is3d ? directorSkill : local2d ? "local" : selectedStyle,
        ...(multi ? {stage3d:true,character,director_ref:reference||undefined} : {}),
        ...(cafe ? { cafe_3d: true } : {}),
        slug: slug.trim() || undefined,
        lang: "vi",
        duration,
        director_mix: false,
        director_skill: !is3d && selectedStyle === "stickman_2d_on_3d" ? directorSkill || undefined : undefined,
        local_2d: local2d,
        preserve_script: !local2d && !is3d && selectedStyle === "stickman_2d_on_3d" && locked2d,
        office_2d: local2d && office2d,
        topic_2d: local2d && office2d ? topic2d : undefined,
        auto_produce: !local2d && autoProduce,
        image_provider: null,
        max_project_cost: 0,
      });
    },
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      if (long && res.job) {
        sessionStorage.setItem('survivalJob', res.job.id);
        setActiveJob(res.job);
        setCreatedSlug(res.slug || null);
        return;
      }
      if (!res.job && res.slug) {
        navigate(`/projects/${encodeURIComponent(res.slug)}?step=${is3d ? "analysis" : "scenes"}`);
        return;
      }
      if (!res.job) return;
      const targetSlug = res.slug || res.job.project_slug || null;
      if (res.auto_produce && targetSlug) {
        navigate(`/projects/${encodeURIComponent(targetSlug)}`, {
          state: { autoJobId: res.job.id },
        });
        return;
      }
      setActiveJob(res.job);
      setCreatedSlug(targetSlug);
    },
    onError: (err) => {
      setActiveJob(null);
      help.report((err as Error).message);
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
      : SKILL_CARDS.filter((card) => card.category === skillFilter);

  return (
    <form onSubmit={handleSubmit} className="space-y-6 pb-8">
      {/* Subtle alerts if needed */}
      {!long && !is3d && imgStatusQ.data && !imgStatusQ.data.cloudflare_configured && (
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
              <span>
                {activeJob.params?.survival ? activeJob.logs?.split("\n").filter(l => l.startsWith("[PROGRESS]")).at(-1)?.replace(/^\[PROGRESS\] \d+% /, "") || "Chuẩn bị phim dài…" : activeJob.stage === "full_auto"
                  ? activeJob.progress_pct >= 90
                    ? "Đang hoàn thiện tiêu đề & SEO…"
                    : activeJob.progress_pct >= 66
                      ? "Đang ghép giọng đọc & dựng video MP4…"
                      : activeJob.progress_pct >= 21
                        ? "Đang tạo hình ảnh tự động (0đ)…"
                        : "Đang viết kịch bản & chia cảnh…"
                  : is3d
                    ? "Đang dựng video 3D trên máy…"
                    : "Đang viết kịch bản & chia cảnh…"}
              </span>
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
          {Boolean(activeJob.params?.survival) && <button type="button" className="underline" onClick={() => api.cancelJob(activeJob.id)}>Tạm dừng sau cảnh hiện tại</button>}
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
                  {activeJob.params?.survival ? activeJob.error : activeJob.user_message_vi || "Chưa tạo được kịch bản video."}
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
                if (activeJob.params?.survival) api.resumeJob(activeJob.id).then(res => {
                  sessionStorage.setItem('survivalJob', res.job.id);
                  setActiveJob(res.job);
                }).catch(e => showToast(e.message, 'error'));
                else genMut.mutate();
              }}
            >
              {activeJob.params?.survival ? 'Tiếp tục' : 'Thử lại'}
            </LoadingButton>
            {Boolean(activeJob.params?.survival) && activeJob.project_slug && <Link to={`/projects/${activeJob.project_slug}`} className="underline">Mở kịch bản</Link>}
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

      {/* 2-Column Layout matching Studio SaaS Design: Left = 3 Steps, Right = Sticky Summary */}
      <div className="space-y-1">
        <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
          Tạo video mới
        </h1>
        <p className="text-[13.5px] text-[var(--studio-muted)]">
          Chọn Skill sản xuất, nhập ý tưởng và cấu hình quy trình tạo video hoàn chỉnh
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_320px] gap-5 items-start">
      <div className="space-y-5 min-w-0">

      {/* Step 1 — Choose Skill + Flow Stepper */}
      <section className="studio-card p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[var(--studio-accent)] text-white text-xs font-bold grid place-items-center shrink-0">1</span>
            <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">Chọn Skill (Flow sản xuất)</h2>
          </div>
          <Link to="/skills" className="text-[12.5px] font-semibold text-[var(--studio-accent)] hover:underline">
            Cửa hàng Skill →
          </Link>
        </div>

        <SkillPicker active={long?"survival":"shorts"} survival={health?.survival} locked={isJobRunning||genMut.isPending}/>

        <div className="flex flex-wrap items-center gap-2 px-3.5 py-2.5 rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] text-[12px] text-[var(--studio-muted)]">
          <span className="font-semibold text-[var(--studio-accent)]">1. Tạo kịch bản &amp; Hook</span>
          <span>→</span>
          <span>2. Thu giọng đọc (0đ)</span>
          <span>→</span>
          <span>3. Dựng hình 2D/3D</span>
          <span>→</span>
          <span>4. Duyệt QA &amp; Xuất bản</span>
        </div>
      </section>

      {/* Step 2 — Idea / Script Card */}
      <section className="studio-card p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[var(--studio-accent)] text-white text-xs font-bold grid place-items-center shrink-0">2</span>
            <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">Nhập ý tưởng hoặc kịch bản</h2>
          </div>
          <span className="studio-badge">
            {long ? 'Phim ngang 16:9' : 'Video dọc 9:16'}
          </span>
        </div>
        {long ? <p className="text-sm text-[var(--studio-muted)]">VieNeu · Người que áo cam · {health?.survival_cloud ? 'Cloudflare miễn phí' : 'Nền cục bộ'} · 0đ. {health?.survival_writer ? 'Nhập ý tưởng hoặc dán lời kể mỗi dòng một cảnh.' : 'Nhập “Mất điện 30 ngày” để dùng tập mẫu hoặc dán lời kể mỗi dòng một cảnh. Ý tưởng mới cần nguồn viết miễn phí.'}</p> : is3d ? (
          <div className="flex items-center gap-2 text-sm font-semibold text-[var(--studio-accent)]">
            <span>{multi ? "3D đa chủ đề" : "Quán cà phê · Mua 2 tặng 1"} · Dựng trên máy 0đ</span>
            {multi && <select className="studio-input p-2 max-w-52" aria-label="Phong cách đạo diễn" value={reference} onChange={e=>setReference(e.target.value)}>
              <option value="">Góc máy mặc định</option>
              <option value="action">Hành động và phản ứng</option>
              {references.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}
            </select>}
            {multi && <select aria-label="Nhân vật chính" className="studio-input p-2" value={character??""} onChange={e=>setCharacter(e.target.value===""?undefined:Number(e.target.value))}>
              <option value="">Tự chọn nhân vật</option>
              {catalog.cast.map((name,id)=><option key={id} value={id}>{name}</option>)}
            </select>}
          </div>
        ) : (
          <label className="flex items-center gap-2 text-sm font-semibold">
            <input type="checkbox" checked={local2d} onChange={e => setLocal2d(e.target.checked)} />
            Hoạt hình 2D trên máy · 0đ
          </label>
        )}
        {!long && local2d && !is3d && (
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={office2d} onChange={e => setOffice2d(e.target.checked)} />
              Tự dựng cảnh 2D đa chủ đề từ lời thoại
            </label>
            {office2d && (
              <select aria-label="Chủ đề 2D" className="studio-input px-2.5 py-1.5 text-xs" value={topic2d} onChange={e => setTopic2d(e.target.value)}>
                <option value="auto">Tự động nhận diện (12 chủ đề)</option>
                <option value="office">Công sở &amp; Họp hành</option>
                <option value="freeship">Mua sắm &amp; Bẫy Freeship</option>
                <option value="shopping">Siêu thị &amp; Bẫy giá</option>
                <option value="finance">Tài chính &amp; Mã QR</option>
                <option value="cafe">Ăn uống &amp; Cà phê</option>
                <option value="home">Gia đình &amp; Đời thường</option>
                <option value="transport">Giao thông &amp; Di chuyển</option>
                <option value="tech">Công nghệ &amp; AI</option>
                <option value="education">Giáo dục &amp; Học tập</option>
                <option value="medical">Y tế &amp; Sức khỏe</option>
                <option value="psychology">Tâm lý &amp; Hành vi</option>
                <option value="science">Khoa học &amp; Nhà máy</option>
                <option value="life">Đời sống &amp; Công viên</option>
              </select>
            )}
          </div>
        )}
        {!long && !is3d && !local2d && (
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={locked2d && selectedStyle === "stickman_2d_on_3d"} onChange={e => {
              setLocked2d(e.target.checked);
              if (e.target.checked) {
                setStyle("stickman_2d_on_3d");
                setAutoProduce(true);
              }
            }} />
            Giữ nguyên kịch bản 2D · mỗi dòng một cảnh hoặc dán bảng phân cảnh
          </label>
        )}
        {help.guide&&<div className="text-sm rounded-xl bg-[var(--studio-accent-soft)] p-3">{help.guide} <button type="button" className="underline" onClick={help.reset}>Xóa ghi nhớ lỗi</button></div>}
        <textarea
          id="idea"
          required
          rows={4}
          value={idea}
          onChange={(e) => {help.clear();setIdea(e.target.value)}}
          placeholder={long ? 'Mất điện 30 ngày' : multi ? "Nhập kịch bản. Ví dụ: Nam quét mã QR tại quầy thanh toán. Anh bất ngờ vì bị trừ tiền." : local2d ? "Nhập lời thoại, mỗi dòng là một cảnh." : "Nhập ý tưởng hoặc dán kịch bản của bạn..."}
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
          <div className={long || is3d ? "hidden" : "flex flex-wrap items-center gap-2"}>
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

          <div className={!long && local2d ? "hidden" : "flex flex-wrap items-center gap-2"}>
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

            <div className={!long && is3d ? "hidden" : "inline-flex items-center gap-1 p-1 rounded-xl bg-[var(--studio-input)] border border-[var(--studio-border)]"}>
              {(long ? [10, 12, 15] : [30, 45, 60]).map((sec) => (
                <button
                  key={sec}
                  type="button"
                  onClick={() => long ? setLongMinutes(sec) : setDuration(sec)}
                  className={`px-3 py-1.5 rounded-lg text-[13px] font-semibold transition-all cursor-pointer ${
                    (long ? longMinutes : duration) === sec
                      ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)] border border-[var(--studio-border-strong)]"
                      : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                  }`}
                >
                  {sec} {long ? 'phút' : 'giây'}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Block 2 — Visual 9:16 Skill Library */}
      {long&&<VoicePanel value={reading} style="Sinh tồn" text={idea.slice(0,1200)} change={p=>{
        setReading(p);
        sessionStorage.setItem("voice.survival",JSON.stringify(p));
      }}/>}
      <section className={long ? 'hidden' : 'studio-card p-5 sm:p-6 space-y-4'}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <span className="w-6 h-6 rounded-full bg-[var(--studio-accent)] text-white text-xs font-bold grid place-items-center shrink-0">3</span>
            <h2 className="text-[15.5px] font-bold text-[var(--studio-title)]">Phong cách hình ảnh &amp; Kiểu dựng</h2>
          </div>
          <div className="studio-segmented" role="group" aria-label="Lọc kiểu dựng video">
            {SKILL_FILTERS.map((f) => {
              const active = skillFilter === f.id;
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setSkillFilter(f.id)}
                  className={`studio-seg-item cursor-pointer ${active ? "studio-seg-active" : ""}`}
                >
                  {f.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 max-w-[680px] gap-4">
          {visibleSkills.map((card) => {
            const active = directorSkill === card.id;
            return (
              <button
                key={card.id || "auto"}
                type="button"
                aria-pressed={active}
                onClick={() => {
                  if (card.id === CAFE || card.id === MULTI) setLocal2d(false);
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
                      <span className="text-[12px] font-semibold leading-snug text-white/85">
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
      </div>{/* end left steps column */}

      {/* Right Sticky Summary Card — Tóm tắt lệnh sản xuất */}
      <aside className="studio-card p-5 space-y-4 lg:sticky lg:top-6">
        <h2 className="text-[15px] font-bold text-[var(--studio-title)]">Tóm tắt lệnh sản xuất</h2>
        <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-3 flex justify-center">
          <div className={`relative overflow-hidden rounded-xl border border-[var(--studio-border)] bg-black ${long ? "w-full aspect-video" : "w-36 aspect-[9/16]"}`}>
            <img
              src={
                long
                  ? "/style-thumbs/survival.jpg"
                  : cafe
                    ? "/style-thumbs/que-cafe.jpg?v=2"
                    : multi
                      ? "/style-thumbs/multi-topic.jpg"
                      : "/style-thumbs/stickman_2d_on_3d.jpg?v=2"
              }
              alt="Xem trước phong cách"
              className="w-full h-full object-cover"
            />
            <span className="absolute top-2 left-2 px-2 py-0.5 rounded-md bg-black/65 text-white text-[10.5px] font-semibold">
              {long ? "16:9" : "9:16"}
            </span>
          </div>
        </div>

        <dl className="space-y-2.5 text-[13px] border-t border-[var(--studio-border)] pt-3">
          <div className="flex items-center justify-between gap-2">
            <dt className="text-[var(--studio-muted)]">Skill đã chọn</dt>
            <dd className="font-semibold text-[var(--studio-title)] text-right">
              {long ? "Người Que Sinh Tồn" : cafe ? "Quán cà phê 3D" : multi ? "3D đa chủ đề" : "Shorts Người Que"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-[var(--studio-muted)]">Thời lượng</dt>
            <dd className="font-semibold text-[var(--studio-title)]">
              {long ? `${longMinutes} phút` : `${duration} giây`}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-[var(--studio-muted)]">Chế độ chạy</dt>
            <dd className="font-semibold text-[var(--studio-title)]">
              {autoProduce ? "Tự động A — Z" : "Duyệt từng bước"}
            </dd>
          </div>
          <div className="flex items-center justify-between gap-2">
            <dt className="text-[var(--studio-muted)]">Chi phí API</dt>
            <dd className="font-semibold text-[var(--studio-accent)]">
              0đ · Dựng trên máy
            </dd>
          </div>
        </dl>

        <LoadingButton
          type="submit"
          loading={genMut.isPending || isJobRunning}
          loadingText={autoProduce ? "Đang dựng video…" : "Đang viết kịch bản…"}
          disabled={!long && !selectedStyle && !local2d && !is3d}
          className="w-full py-3 text-[14.5px] rounded-xl justify-center"
        >
          <span className="inline-flex items-center gap-2">
            {long ? (autoProduce ? 'Dựng phim A → Z' : 'Bắt đầu tạo kịch bản') : is3d ? (autoProduce ? "Dựng video 3D" : "Tạo storyboard 3D") : local2d ? "Tạo cảnh 2D" : autoProduce ? "Chạy tự động A → Z" : "Bắt đầu tạo kịch bản"}
            <ArrowRight className="w-4 h-4" strokeWidth={2.2} />
          </span>
        </LoadingButton>
      </aside>
      </div>{/* end 2-col grid */}

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </form>
  );
}
