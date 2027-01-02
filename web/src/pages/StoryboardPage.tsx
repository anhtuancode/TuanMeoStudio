import {VoicePanel, type Profile} from "../components/VoiceStudio";
import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import SurvivalReview from "../components/storyboard/SurvivalReview";
import { Link, useLocation, useParams, useSearchParams } from "react-router-dom";
const StageEditor = lazy(() => import('../components/storyboard/StageEditor'));
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  Download,
  Film,
  Image as ImageIcon,
  Loader2,
  RefreshCw,
  RotateCcw,
  Save,
  Sparkles,
  Upload,
  UploadCloud,
} from "lucide-react";
import { api } from "../api";
import { Accordion } from "../components/Accordion";
import { MultichannelSyncCard } from "../components/MultichannelSyncCard";
import { GoogleFlowPanel } from "../components/GoogleFlowPanel";
import { LoadingButton, PageSkeleton } from "../components/LoadingUI";
import { PublishResultModal, type PublishModalState } from "../components/PublishResultModal";
import { YouTubeStatus, vnTime } from "../components/YouTubeStatus";
import { StatusBadge, type BadgeTone } from "../components/StatusBadge";
import { ToastStack, useToast, type ToastTone } from "../components/Toast";
import { ShotStrip } from "../components/storyboard/ShotStrip";
import { RenderReviewPanel } from "../components/storyboard/RenderReviewPanel";
import { WorkflowStepper, defaultStepFromStatus, type WorkflowStep } from "../components/storyboard/WorkflowStepper";
import { formatQaIssueVi, formatSceneNumber, formatVoiceLabel } from "../lib/viLabels";
import { youtubeSchedule } from "../lib/youtubeSchedule";
import type { LocalizationBlock, ProjectDetail, SceneItem, StickmanCastItem, VoicePreset } from "../types";

import { StickmanEditor, stickmanDraft } from "../components/storyboard/stickmanDraft";

const ContentAnalysisPanel = lazy(() => import("../components/storyboard/ContentAnalysisPanel")
  .then(module => ({ default: module.ContentAnalysisPanel })));

const MOTIONS = [
  { value: "zoom_in", label: "Phóng to dần" },
  { value: "zoom_out", label: "Thu nhỏ dần" },
  { value: "pan_left", label: "Lia sang trái" },
  { value: "pan_right", label: "Lia sang phải" },
  { value: "shake", label: "Rung kịch tính" },
  { value: "static", label: "Đứng yên" },
];

function rateToSlider(rate?: string): number {
  const m = (rate || "+12%").match(/([+-]?\d+)/);
  const pct = m ? Number(m[1]) : 12;
  return Math.max(0, Math.min(20, pct));
}

function sliderToMultiplier(pct: number): string {
  return `${(1 + pct / 100).toFixed(2)}x`;
}

function highlightsToString(hw?: Record<string, string> | string[]): string {
  if (!hw) return "";
  if (Array.isArray(hw)) return hw.join(", ");
  return Object.keys(hw).join(", ");
}

function stringToHighlights(text: string): string[] {
  return text
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
}

function SceneCard({
  slug,
  index,
  scene,
  localizedNarration,
  localizedSubtitle,
  localizedHighlights,
  subtitleRenderer,
  initialShot,
  hasQaIssue,
  onDirty,
  isStickmanProject,
  integrated,
  local2d,
  stickmanCast,
  voicePresets,
  onNotify,
}: {
  slug: string;
  index: number;
  scene: SceneItem;
  localizedNarration: string;
  localizedSubtitle: string;
  localizedHighlights: string;
  subtitleRenderer: "ass" | "remotion";
  initialShot?: string;
  hasQaIssue: boolean;
  onDirty: (id: string, dirty: boolean) => void;
  isStickmanProject: boolean;
  integrated: boolean;
  local2d: boolean;
  stickmanCast: StickmanCastItem[];
  voicePresets: VoicePreset[];
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const imgInputRef = useRef<HTMLInputElement | null>(null);

  const [narration, setNarration] = useState(localizedNarration);
  const [highlights, setHighlights] = useState(localizedHighlights);
  const [subtitleText, setSubtitleText] = useState(localizedSubtitle);
  const [imagePrompt, setImagePrompt] = useState(scene.image_prompt ?? "");
  const [motion, setMotion] = useState(scene.motion ?? "zoom_in");
  const [source, setSource] = useState(scene.visual.source ?? "auto");
  const activeSource = source === "auto" ? scene.render_source : source;
  const [mode, setMode] = useState<"camera" | "i2v">(scene.visual?.mode ?? "camera");
  const [motionPrompt, setMotionPrompt] = useState(scene.visual?.motion_prompt ?? "");
  const [dragOver, setDragOver] = useState(false);
  const [actors, setActors] = useState(() => stickmanDraft(scene));
  const actorsChanged = JSON.stringify(actors) !== JSON.stringify(stickmanDraft(scene));
  const [imgBust, setImgBust] = useState(0);
  const [sceneStyle, setSceneStyle] = useState(scene.scene_style ?? "");
  const [sfxCue, setSfxCue] = useState(scene.sfx ?? "");
  const [anchors, setAnchors] = useState<Record<number, string>>({});
  const [pauseMs, setPauseMs] = useState<number>(scene.pause_after_ms ?? 0);
  const [reading,setReading]=useState<Profile|null>(scene.voice_profile??null);
  const readingChanged=JSON.stringify(reading)!==JSON.stringify(scene.voice_profile??null);
  const [delivery, setDelivery] = useState(scene.voice_direction ?? { emotion: "auto", emphasis: "", pause_before_ms: 0 });
  const deliveryChanged = delivery.emotion !== (scene.voice_direction?.emotion ?? "auto") ||
    delivery.emphasis !== (scene.voice_direction?.emphasis ?? "") ||
    delivery.pause_before_ms !== (scene.voice_direction?.pause_before_ms ?? 0);
  const [reactionIcon, setReactionIcon] = useState(scene.reaction_icon ?? "none");
  const [shotFrames, setShotFrames] = useState<number[]>();
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const hasChanges = source !== (scene.visual.source ?? "auto") || actorsChanged || narration !== localizedNarration || subtitleText !== localizedSubtitle ||
    highlights !== localizedHighlights || imagePrompt !== (scene.image_prompt ?? "") ||
    motion !== (scene.motion ?? "zoom_in") || mode !== scene.visual.mode ||
    motionPrompt !== scene.visual.motion_prompt || sceneStyle !== (scene.scene_style ?? "") ||
    sfxCue !== (scene.sfx ?? "") || Object.keys(anchors).length > 0 || pauseMs !== (scene.pause_after_ms ?? 0) ||
    reactionIcon !== (scene.reaction_icon ?? "none") || deliveryChanged || readingChanged;
  useEffect(() => {
    onDirty(scene.id, hasChanges);
    return () => onDirty(scene.id, false);
  }, [hasChanges, scene.id, onDirty]);

  const sfxQ = useQuery({
    queryKey: ["sfx-catalog"],
    queryFn: api.listSfxCatalog,
    staleTime: 5 * 60_000,
  });

  const importVoice = useMutation({
    mutationFn: (file: File) => api.uploadSceneVoice(slug, scene.id, file),
    onSuccess: () => {
      setPreviewUrl(null);
      setShotFrames(undefined);
      return qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: err => onNotify(err.message, "error"),
  });
  const previewMut = useMutation({
    mutationFn: async () => {
      if (hasChanges) await saveMut.mutateAsync();
      return api.previewScene(slug, scene.id, subtitleRenderer);
    },
    onSuccess: (res) => {
      setPreviewUrl(res.preview_url);
      setShotFrames(res.shot_frames);
      onNotify(res.missing_phrases.length ? "Không tìm thấy cụm lời. Đã canh lại theo nhịp đọc."
        : res.short_shots.length ? "Có góc ngắn hơn 0,8 giây. Kiểm tra nhịp cắt."
        : `Đã dựng bản xem thử Cảnh ${index} (có tiếng & chuyển động).`);
    },
    onError: (err) => onNotify(`Chưa dựng được xem thử Cảnh ${index}: ${(err as Error).message}`, "error"),
  });

  useEffect(() => {
    setActors(stickmanDraft(scene));
  }, [scene.stickman_overlay, scene.active_speaker_id, scene.subtitle_y_ratio, scene.character_ids, scene.camera_angle]);

  const recompositeMut = useMutation({
    mutationFn: async () => {
      if (actorsChanged) await api.patchScene(slug, scene.id, actors);
      if (scene.shots?.length) {
        if (!actorsChanged) return;
      } else if (!actorsChanged || !scene.has_bg_layer) await api.recompositeScene(slug, scene.id);
    },
    onSuccess: () => {
      setImgBust(Date.now());
      setPreviewUrl(null);
      onNotify(scene.shots?.length ? "Đã lưu nhân vật. Xem thử cảnh để kiểm tra các góc."
        : `Đã ghép lại nhân vật 2D cho Cảnh ${index} ($0 — tức thì)!`);
      qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: (err) => onNotify(`Chưa ghép lại được: ${(err as Error).message}`, "error"),
  });

  useEffect(() => {
    setNarration(localizedNarration);
    setSubtitleText(localizedSubtitle);
    setHighlights(localizedHighlights);
  }, [localizedNarration, localizedSubtitle, localizedHighlights]);

  const saveMut = useMutation({
    mutationFn: () =>
      api.patchScene(slug, scene.id, {
        lang: "vi",
        narration,
        subtitle_text: subtitleText,
        ...(highlights !== localizedHighlights ? { highlight_words: stringToHighlights(highlights) } : {}),
        image_prompt: imagePrompt,
        motion,
        "visual.mode": mode,
        ...(source !== (scene.visual.source ?? "auto") ? { "visual.source": source } : {}),
        motion_prompt: motionPrompt,
        scene_style: sceneStyle,
        sfx: sfxCue,
        sfx_anchors: anchors,
        ...(pauseMs !== (scene.pause_after_ms ?? 0) ? { pause_after_ms: pauseMs } : {}),
        ...(readingChanged ? {voice_profile:reading} : {}),
        ...(deliveryChanged ? { voice_direction: delivery } : {}),
        reaction_icon: reactionIcon,
        ...(actorsChanged ? actors : {}),
      }),
    onSuccess: () => {
      setPreviewUrl(null);
      setShotFrames(undefined);
      setAnchors({});
      if (actorsChanged) setImgBust(Date.now());
      onNotify(`Đã lưu Cảnh ${index}.`);
      return qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: (err) => onNotify(`Chưa lưu được Cảnh ${index}: ${(err as Error).message}`, "error"),
  });

  const regenMut = useMutation({
    mutationFn: () => api.triggerStage(slug, "image", { scene_id: scene.id, force: true }),
    onSuccess: () => {
      onNotify(`Đang tạo lại ảnh cho Cảnh ${index}. Xem tiến độ ở Tiến trình chạy.`, "info");
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err) => onNotify(`Chưa tạo lại được ảnh: ${(err as Error).message}`, "error"),
  });

  const uploadImageMut = useMutation({
    mutationFn: (file: File) => {
      const ext = file.name.split(".").pop() || "png";
      const renamed = new File([file], `${scene.id}.${ext}`, { type: file.type });
      return api.uploadSceneImagesBatch(slug, [renamed]);
    },
    onSuccess: (res) => {
      if (res.matched.length > 0) {
        onNotify(`Đã thay ảnh mới cho Cảnh ${index}.`);
        qc.invalidateQueries({ queryKey: ["project", slug] });
      } else {
        onNotify(`Ảnh chưa hợp lệ: ${res.skipped[0]?.reason || "Vui lòng chọn tệp PNG/JPG/WebP."}`, "error");
      }
    },
    onError: (err) => onNotify(`Chưa tải được ảnh: ${(err as Error).message}`, "error"),
  });

  const uploadClipMut = useMutation({
    mutationFn: (file: File) => api.uploadSceneClip(slug, scene.id, file),
    onSuccess: () => {
      onNotify(`Đã thêm clip chuyển động cho Cảnh ${index}.`);
      qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: (err) => onNotify(`Clip chưa hợp lệ cho Cảnh ${index}: ${(err as Error).message}`, "error"),
  });

  const handleCopyPrompt = async () => {
    try {
      await navigator.clipboard.writeText(motionPrompt || imagePrompt || narration || "");
      onNotify(`Đã sao chép mô tả chuyển động của Cảnh ${index}.`);
    } catch {
      onNotify("Trình duyệt không cho phép sao chép tự động.", "error");
    }
  };

  const handleDropClip = (e: React.DragEvent) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) uploadClipMut.mutate(file);
  };

  return (
    <div
      id={`scene-card-${scene.id}`}
      className={`rounded-2xl border p-5 bg-white space-y-4 transition-colors ${
        hasQaIssue ? "border-[#FCA5A5] ring-2 ring-[#FEE2E2]" : "border-[#E2E8F0]"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm font-bold text-[#0F172A]">Cảnh {index}</span>
          {scene.scene_style && (
            <StatusBadge
              tone="info"
              label={
                scene.scene_style === "whiteboard_sketch"
                  ? "Bảng trắng"
                  : scene.scene_style === "tech_3d_cutaway"
                    ? "Giải phẫu 3D"
                    : scene.scene_style === "paper_stop_motion"
                      ? "Cắt giấy 3D"
                      : scene.scene_style === "historical_storybook"
                        ? "Lịch sử"
                        : scene.scene_style
              }
            />
          )}
          {scene.has_clip && <StatusBadge tone="info" label={activeSource === "clip" ? "Dùng clip" : "Clip được giữ lại"} />}
          {hasQaIssue && <StatusBadge tone="danger" label="Cần kiểm tra" />}
        </div>
        <div className="flex items-center gap-2">
          {(scene.has_image || scene.has_clip || sceneStyle === "whiteboard_sketch") && (
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={previewMut.isPending}
              disabled={saveMut.isPending || recompositeMut.isPending}
              loadingText="Đang dựng..."
              icon={<Film className="w-3.5 h-3.5" strokeWidth={1.75} />}
              onClick={() => previewMut.mutate()}
            >
              {hasChanges ? "Lưu và xem thử" : "Xem thử cảnh"}
            </LoadingButton>
          )}
          <LoadingButton
            size="sm"
            variant="soft"
            loading={saveMut.isPending}
            disabled={previewMut.isPending || recompositeMut.isPending}
            loadingText="Đang lưu..."
            icon={<Save className="w-3.5 h-3.5" strokeWidth={1.75} />}
            onClick={() => saveMut.mutate()}
          >
            {hasChanges ? "Lưu thay đổi" : "Lưu cảnh"}
          </LoadingButton>
        </div>
      </div>

      {local2d && <label className="inline-flex items-center gap-2 text-xs cursor-pointer">
        <span className="studio-btn-secondary px-3 py-2 rounded-lg">{scene.voice_file ? "Đổi file lời thoại" : "Nhập lời thoại thu sẵn"}</span>
        <input type="file" className="sr-only" disabled={importVoice.isPending} accept=".mp3,.wav,.ogg,.m4a"
          onChange={e => { const file = e.target.files?.[0]; if (file) importVoice.mutate(file); e.target.value = ""; }} />
        {importVoice.isPending ? "Đang nhập…" : scene.voice_file ? "Dùng giọng đã nhập" : "Giọng VieNeu trên máy"}
      </label>}
      {!integrated && sceneStyle !== "whiteboard_sketch" && (
        <ShotStrip slug={slug} scene={scene} initialShot={initialShot} frames={shotFrames} onNotify={onNotify}
          disabled={hasChanges || previewMut.isPending || saveMut.isPending}
          onChange={() => { setSource("image"); setMode("camera"); setPreviewUrl(null); setShotFrames(undefined); }} />
      )}
      <div className="grid grid-cols-1 sm:grid-cols-12 gap-4 items-start">
        {/* 9:16 Media Column */}
        <div className="sm:col-span-4 space-y-2.5">
          <div className="aspect-[9/16] max-h-60 mx-auto rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] overflow-hidden flex items-center justify-center">
            {previewUrl && !hasChanges ? (
              <video key={previewUrl} src={previewUrl} controls autoPlay className="w-full h-full object-cover" />
            ) : activeSource === "clip" && scene.clip_url ? (
              <video src={scene.clip_url} controls muted className="w-full h-full object-cover" />
            ) : scene.image_url ? (
              <img
                src={imgBust ? `${scene.image_url}${scene.image_url.includes("?") ? "&" : "?"}t=${imgBust}` : scene.image_url}
                alt={`Cảnh ${index}`}
                loading="lazy"
                className="w-full h-full object-cover"
              />
            ) : (
              <div className="text-xs text-[#64748B] flex flex-col items-center gap-1.5">
                <ImageIcon className="w-6 h-6 text-[#94A3B8]" strokeWidth={1.75} />
                Chưa có ảnh
              </div>
            )}
          </div>

          <input
            ref={imgInputRef}
            type="file"
            accept="image/png,image/jpeg,image/webp"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) uploadImageMut.mutate(f);
              e.target.value = "";
            }}
          />

          {(scene.has_clip || scene.visual.source) && (
            <label className="block text-xs font-semibold text-[#475569]">Nguồn dựng
              <select className="mt-1 w-full rounded-lg border border-[#E2E8F0] bg-white p-2 text-xs font-normal"
                value={source} onChange={e => {
                  setSource(e.target.value as typeof source);
                  setPreviewUrl(null);
                }}>
                <option value="auto">Tự động · {scene.has_clip ? "Ưu tiên clip" : "Ảnh"}</option>
                <option value="image" disabled={!scene.has_image}>{scene.has_bg_layer ? "Ảnh ghép nhân vật" : "Ảnh tĩnh"}</option>
                <option value="clip" disabled={!scene.has_clip}>Clip có sẵn</option>
              </select>
            </label>
          )}
          {!scene.shots?.length && <button
            type="button"
            onClick={() => imgInputRef.current?.click() }
            disabled={uploadImageMut.isPending}
            className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
          >
            <ImageIcon className="w-3.5 h-3.5" strokeWidth={1.75} />
            {uploadImageMut.isPending ? "Đang tải..." : "Đổi ảnh"}
          </button>}

          <label
            onDragOver={(e) => {
              e.preventDefault();
              setDragOver(true);
            }}
            onDragLeave={() => setDragOver(false)}
            onDrop={handleDropClip}
            className={`block rounded-xl border border-dashed px-2.5 py-2.5 text-center text-[11px] font-medium cursor-pointer transition-colors ${
              dragOver
                ? "border-[#4F46E5] bg-[#EEF2FF] text-[#4F46E5]"
                : "border-[#CBD5E1] bg-[#F8FAFC] text-[#64748B] hover:border-[#4F46E5]/60"
            }`}
          >
            <Upload className="w-3.5 h-3.5 mx-auto mb-1" strokeWidth={1.75} />
            {uploadClipMut.isPending ? "Đang kiểm tra clip..." : "Thả clip chuyển động .mp4"}
            <input
              type="file"
              accept=".mp4,video/mp4"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) uploadClipMut.mutate(file);
                e.target.value = "";
              }}
            />
          </label>
        </div>

        {/* Narration & Highlights */}
        <div className="sm:col-span-8 space-y-3">
          <div>
            <label className="block text-xs font-semibold text-[#334155] mb-1.5">
              Lời thoại đọc
            </label>
            <textarea
              rows={3}
              value={narration}
              onChange={(e) => setNarration(e.target.value)}
              placeholder="Nhập lời thoại tiếng Việt cho cảnh này..."
              className="w-full px-3.5 py-2.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-sm text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5] leading-relaxed"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#334155] mb-1.5">
              Từ khóa tô màu nổi bật (cách nhau dấu phẩy)
            </label>
            <input
              value={highlights}
              onChange={(e) => setHighlights(e.target.value)}
              placeholder="Ví dụ: số 404, khóa xích"
              className="w-full px-3.5 py-2 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A] focus:bg-white focus:outline-none focus:border-[#4F46E5]"
            />
          </div>

          <Accordion title="Sửa mô tả vẽ ảnh & chuyển động">
            <div className="space-y-3 pt-1">
              <div>
                <label className="block text-xs font-semibold text-[#334155] mb-1">
                  Phụ đề (ngắt cụm bằng |, để trống để ẩn)
                </label>
                <input
                  value={subtitleText}
                  onChange={(e) => setSubtitleText(e.target.value)}
                  placeholder="Nhập nội dung phụ đề"
                  className="w-full px-3 py-1.5 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#0F172A]"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-[#334155] mb-1">
                  Mô tả vẽ ảnh
                </label>
                <textarea
                  rows={2}
                  value={imagePrompt}
                  onChange={(e) => setImagePrompt(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#334155]"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Phong cách riêng cho cảnh này
                  </label>
                  <select
                    value={sceneStyle}
                    onChange={(e) => setSceneStyle(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value="">Theo phong cách chính của video</option>
                    <option value="stickman_2d_on_3d">Người que 2D nền 3D (2.5D)</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Hiệu ứng đầu cảnh (CC0)
                  </label>
                  <select
                    value={sfxCue}
                    onChange={(e) => setSfxCue(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value="">Tự động theo chuyển cảnh</option>
                    {(sfxQ.data?.cues ?? []).map((cue) => (
                      <option key={cue.id} value={cue.id}>
                        {cue.label_vi}
                      </option>
                    ))}
                  </select>
                </div>
                {scene.sfx_cues?.map((cue, i) => cue.type === "beat" && cue.offset_sec == null && (
                  <label key={i} className="block text-xs font-semibold text-[#334155]">
                    Từ khóa phát {cue.sfx}
                    <input
                      className="mt-1 w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                      value={anchors[i] ?? cue.anchor_word ?? ""}
                      onChange={(e) => setAnchors({ ...anchors, [i]: e.target.value })}
                    />
                  </label>
                ))}
                <VoicePanel value={reading} scene={scene.id} text={narration} change={setReading}/>
                <label className="block text-xs font-semibold text-[#334155]">Cách đọc
                  <select className="mt-1 w-full px-3 py-1.5 rounded-lg border bg-white"
                    value={delivery.emotion} onChange={e => setDelivery({ ...delivery, emotion: e.target.value })}>
                    <option value="auto">Tự động theo từng câu</option>
                    <option value="neutral">Bình thường</option>
                    <option value="curious">Tò mò</option>
                    <option value="surprised">Bất ngờ</option>
                    <option value="excited">Hào hứng</option>
                    <option value="serious">Nghiêm túc</option>
                    <option value="calm">Điềm tĩnh</option>
                  </select>
                </label>
                <label className="block text-xs font-semibold text-[#334155]">Cụm từ nhấn giọng
                  <input className="mt-1 w-full px-3 py-1.5 rounded-lg border bg-white" maxLength={120}
                    placeholder="Theo từ nhấn phụ đề" value={delivery.emphasis}
                    onChange={e => setDelivery({ ...delivery, emphasis: e.target.value })} />
                </label>
                <label className="block text-xs font-semibold text-[#334155]">Nghỉ trước từ nhấn
                  <select className="mt-1 w-full px-3 py-1.5 rounded-lg border bg-white" value={delivery.pause_before_ms}
                    onChange={e => setDelivery({ ...delivery, pause_before_ms: Number(e.target.value) })}>
                    {[0, 100, 200, 300, 400].map(ms => <option key={ms} value={ms}>{ms} ms</option>)}
                  </select>
                </label>
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Khoảng nghỉ sau cảnh
                  </label>
                  <select
                    value={pauseMs}
                    onChange={(e) => setPauseMs(Number(e.target.value))}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value={0}>Không nghỉ (liền mạch)</option>
                    <option value={300}>Nghỉ nhẹ 0.3s</option>
                    <option value={450}>Nghỉ nhấn 0.45s</option>
                    <option value={650}>Nghỉ kịch tính 0.65s</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Biểu tượng cảm xúc bật ra (Người que)
                  </label>
                  <select
                    value={reactionIcon}
                    onChange={(e) => setReactionIcon(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value="none">Không dùng</option>
                    <option value="question">Dấu hỏi (?)</option>
                    <option value="exclamation">Giật mình (!)</option>
                    <option value="bulb">Bóng đèn ý tưởng</option>
                    <option value="bolt">Sét năng lượng</option>
                    <option value="cross">Sai / Cảnh báo (X)</option>
                    <option value="check">Đúng / Hoàn thành</option>
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Chuyển động máy quay
                  </label>
                  <select
                    value={motion}
                    onChange={(e) => setMotion(e.target.value)}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    {MOTIONS.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-[#334155] mb-1">
                    Kiểu hiển thị cảnh
                  </label>
                  <select
                    value={mode}
                    onChange={(e) => setMode(e.target.value as "camera" | "i2v")}
                    className="w-full px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#0F172A]"
                  >
                    <option value="camera">Ảnh tĩnh có chuyển động nhẹ</option>
                    <option value="i2v">Dùng clip chuyển động (.mp4)</option>
                  </select>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-semibold text-[#334155]">Mô tả chuyển động video</label>
                  <button
                    type="button"
                    onClick={handleCopyPrompt}
                    className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#4F46E5]"
                  >
                    <Copy className="w-3 h-3" strokeWidth={1.75} />
                    Sao chép
                  </button>
                </div>
                <textarea
                  rows={2}
                  value={motionPrompt}
                  onChange={(e) => setMotionPrompt(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-xs text-[#334155]"
                />
              </div>

              {!local2d && !scene.shots?.length && <button
                type="button"
                onClick={() => regenMut.mutate()}
                disabled={regenMut.isPending}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155]"
              >
                <RefreshCw className="w-3.5 h-3.5" strokeWidth={1.75} />
                Tạo lại ảnh cảnh này bằng AI
              </button>}
            </div>
          </Accordion>

          {scene.visual_warnings?.map(message => <p key={message} role="alert" className="text-sm text-[var(--studio-warning)]">{message}</p>)}
          {!integrated && (isStickmanProject || scene.has_bg_layer || scene.stickman_overlay?.length) && scene.shot_type !== "macro_object_only" && (
            <Accordion title="Nhân vật 2D và khung Shorts">
              <div className="space-y-2.5 pt-1 text-xs">
                {activeSource === "clip" && (
                  <div className="rounded-xl bg-amber-50 p-3 text-amber-900">
                    Clip giữ hình ảnh gốc. Chọn ảnh ghép để áp dụng tư thế, biểu cảm và nhép miệng.
                    {scene.has_image && <button type="button" className="block mt-1 text-[#4F46E5] font-semibold"
                      onClick={() => { setSource("image"); setPreviewUrl(null); }}>Dùng ảnh ghép, giữ clip</button>}
                  </div>
                )}
                <StickmanEditor slug={slug} scene={scene} cast={stickmanCast} voices={voicePresets} motion={motion}
                  draft={actors} onChange={setActors} narration={narration}
                  subtitle={subtitleText} shot={scene.shot_type ?? "medium_scene"} />
                <button
                  type="button"
                  disabled={recompositeMut.isPending || saveMut.isPending || !scene.has_image}
                  onClick={() => recompositeMut.mutate()}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#4F46E5] hover:bg-[#4338CA] disabled:opacity-60 text-white text-xs font-semibold"
                >
                  <Sparkles className="w-3.5 h-3.5" strokeWidth={2} />
                  {recompositeMut.isPending ? "Đang lưu..." : scene.shots?.length ? "Lưu nhân vật" : "Lưu và ghép lại nhân vật"}
                </button>
              </div>
            </Accordion>
          )}
        </div>
      </div>
    </div>
  );
}

function Preflight({ slug, scenes, disabled, edit }: {
  slug: string; scenes: SceneItem[]; disabled: boolean; edit: (id: string, shot?: string) => void;
}) {
  const check = useMutation({ mutationFn: () => api.preflight(slug) });
  const data = check.data;
  const media = `/api/projects/${encodeURIComponent(slug)}/media/.build_tmp/vi/`;
  const [playing, setPlaying] = useState<string>();
  return <section className="studio-card p-4 space-y-2 text-sm">
    <LoadingButton loading={check.isPending} disabled={disabled} onClick={() => check.mutate()}>
      Kiểm tra trước khi xuất
    </LoadingButton>
    {check.error && <p role="alert" className="text-red-600">{check.error.message}</p>}
    {data?.scenes && <p>Dựng {data.rendered?.length} góc · Dùng lại {data.reused?.length} góc. Chọn ảnh để sửa góc.</p>}
    {data?.issues.map((issue, i) => <button key={i} type="button" onClick={() => edit(issue.scene_id, issue.shot_id ?? undefined)}
      className="block text-left rounded-lg p-2 bg-[var(--studio-input)]">
      <strong>{formatSceneNumber(issue.scene_id, scenes)} · {(issue.frame / data.fps).toFixed(2)}s</strong>
      {issue.shot_id && ` · Góc ${(scenes.find(s => s.id === issue.scene_id)?.shots?.findIndex(s => s.id === issue.shot_id) ?? -1) + 1}`}
      <span className="block">{issue.message}</span>
    </button>)}
    {data?.scenes?.map(row => <details key={row.scene_id} open={data.issues.some(i => i.scene_id === row.scene_id)}>
      <summary className="cursor-pointer font-medium">{formatSceneNumber(row.scene_id, scenes)} · {row.samples.length} mốc</summary>
      <div className="flex gap-2 overflow-x-auto py-2">
        {row.samples.map(sample => <div key={sample.frame} className="shrink-0 w-32">
          <button type="button" onClick={() => edit(row.scene_id, sample.shot_id ?? undefined)}>
            <img src={media + sample.image + "?v=" + check.submittedAt} alt={`Khung ${sample.frame}`} className="rounded-lg w-full" />
            <span>{(sample.frame / data.fps).toFixed(2)}s</span>
          </button>
          {sample.motion && <button type="button" className="block text-[var(--studio-accent)]"
            onClick={() => setPlaying(playing === sample.image ? undefined : sample.image)}>
            {playing === sample.image ? "Đóng" : "Xem chuyển động"}
          </button>}
          {sample.motion && playing === sample.image && <video controls autoPlay muted playsInline
            src={media + sample.motion.file + "?v=" + check.submittedAt + "#t=" + sample.motion.start + "," + sample.motion.end}
            onTimeUpdate={e => { if (e.currentTarget.currentTime >= sample.motion!.end) e.currentTarget.pause(); }} />}
        </div>)}
      </div>
    </details>)}
  </section>;
}

function ProductionTime({ stats }: { stats?: ProjectDetail["qa_report"] }) {
  const [elapsed, setElapsed] = useState(0);
  const [started, setStarted] = useState<number>();
  const [now, setNow] = useState(0);
  useEffect(() => {
    if (started === undefined) return;
    const timer = window.setInterval(() => setNow(performance.now()), 1000);
    return () => window.clearInterval(timer);
  }, [started]);
  const run = stats?.production;
  const active = elapsed + (started === undefined ? 0 : now - started);
  return <details className="studio-card px-4 py-2 text-sm">
    <summary className="cursor-pointer">Thời gian sản xuất</summary>
    <div className="mt-2 flex flex-wrap items-center gap-3">
      <span>Thao tác trong phiên này {Math.floor(active / 1000)} giây</span>
      <button type="button" className="studio-btn-secondary px-3 py-1 rounded-lg" onClick={() => {
        const time = performance.now();
        if (started !== undefined) setElapsed(elapsed + time - started);
        setNow(time);
        setStarted(started === undefined ? time : undefined);
      }}>{started === undefined ? "Đo thời gian thao tác" : "Tạm dừng"}</button>
      <button type="button" onClick={() => { setElapsed(0); setStarted(undefined); }}>Đặt lại</button>
    </div>
    {run && <div className="mt-2">
      {run.pipeline && <p>Toàn quy trình {run.pipeline.total_seconds.toFixed(1)}s · {
        Object.entries(run.pipeline.seconds).map(([stage, seconds]) =>
          ({ preflight: "Kiểm tra", script: "Kịch bản", voice: "Giọng", images: "Hình", render: "Dựng", seo: "SEO" }[stage] ?? stage)
          + " " + seconds.toFixed(1) + "s").join(" · ")
      }</p>}
      <p>Lần xuất gần nhất {run.total_seconds.toFixed(1)} giây · Dựng {run.rendered.length} · Dùng lại {run.reused.length}</p>
      <p className="text-[var(--studio-muted)]">
        {run.image_seconds !== undefined && `Chuẩn bị hình ${run.image_seconds.toFixed(1)}s · `}
        Thoại {run.seconds.voice.toFixed(1)}s · Góc quay {run.seconds.shots.toFixed(1)}s · Ghép {run.seconds.assembly.toFixed(1)}s ·
        Xuất {run.seconds.encode.toFixed(1)}s · QA {run.seconds.qa.toFixed(1)}s · Sửa {run.seconds.repair.toFixed(1)}s
      </p>
    </div>}
  </details>;
}

export default function StoryboardPage() {
  const { slug = "" } = useParams();
  const location = useLocation();
  const [searchParams, setSearchParams] = useSearchParams();
  const qc = useQueryClient();
  const batchUploadRef = useRef<HTMLInputElement | null>(null);
  const { toasts, showToast, dismiss } = useToast(3000);

  const [subtitle, setSubtitle] = useState<"ass" | "remotion">("ass");
  const [workflowStep, setWorkflowStep] = useState<WorkflowStep | null>(null);
  const [editTarget, setEditTarget] = useState<{ id: string; shot?: string }>();
  const [pendingJobId, setPendingJobId] = useState<string>();
  const [dirtyScenes, setDirtyScenes] = useState<string[]>([]);
  const onDirty = useCallback((id: string, dirty: boolean) => {
    setDirtyScenes(old => dirty ? (old.includes(id) ? old : [...old, id]) : old.filter(s => s !== id));
  }, []);
  const [titleInput, setTitleInput] = useState("");
  const [titleInitSlug, setTitleInitSlug] = useState("");
  const navAutoJobId = (location.state as { autoJobId?: string } | null)?.autoJobId;

  const jobsQ = useQuery({
    queryKey: ["jobs"],
    queryFn: api.listJobs,
    refetchInterval: 2500,
  });

  const latestSlugJob = (jobsQ.data?.jobs ?? []).find(
    (j) =>
      (navAutoJobId && j.id === navAutoJobId) ||
      (j.project_slug === slug && (j.kind === "full_auto" || j.stage === "full_auto"))
  );
  const isFullAutoRunning = Boolean(
    latestSlugJob &&
      (latestSlugJob.status === "RUNNING" ||
        latestSlugJob.status === "QUEUED" ||
        latestSlugJob.status === "PENDING")
  );
  const isFullAutoFailed = Boolean(
    latestSlugJob &&
      (latestSlugJob.status === "FAILED" || latestSlugJob.status === "INTERRUPTED")
  );

  const latestRenderJob = (jobsQ.data?.jobs ?? []).find(
    (j) => j.project_slug === slug && (j.stage === "render" || j.stage === "threads_render" || j.kind === "render")
  );
  const isRenderRunning = Boolean(
    latestRenderJob &&
      (latestRenderJob.status === "RUNNING" ||
        latestRenderJob.status === "QUEUED" ||
        latestRenderJob.status === "PENDING")
  );
  const latestStageJob = (jobsQ.data?.jobs ?? []).find(
    (j) =>
      j.project_slug === slug &&
      j.kind === "stage" &&
      (j.stage === "render" || j.stage === "threads_render" || j.stage === "image" || j.stage === "qa" || j.stage === "i2v")
  );
  const activeJob = jobsQ.data?.jobs.find((j) => j.project_slug === slug &&
    ["image", "i2v", "render", "threads_render", "qa", "full_auto", "seo"].includes(j.stage || "") &&
    ["RUNNING", "QUEUED", "PENDING"].includes(j.status));
  const pendingJob = jobsQ.data?.jobs.find(j => j.id === (pendingJobId || navAutoJobId));
  const isStageJobFailed = Boolean(
    latestStageJob &&
      !isRenderRunning &&
      !isFullAutoRunning &&
      (latestStageJob.status === "FAILED" || latestStageJob.status === "INTERRUPTED")
  );
  const [renderBust, setRenderBust] = useState(0);
  useEffect(() => {
    if (activeJob && ["render", "threads_render", "full_auto"].includes(activeJob.stage || "")) setPendingJobId(activeJob.id);
  }, [activeJob]);
  const lastFinished = useRef("");
  const lastTransition = useRef("");
  const latestProduction = (jobsQ.data?.jobs ?? []).find(j => j.project_slug === slug &&
    ["image", "i2v", "render", "threads_render", "qa", "full_auto", "seo"].includes(j.stage || ""));
  useEffect(() => {
    if (!latestProduction?.finished_at || lastFinished.current === latestProduction.id) return;
    lastFinished.current = latestProduction.id;
    setRenderBust(Date.now());
    qc.invalidateQueries({ queryKey: ["project", slug] });
    if (latestProduction.stage === "seo") qc.invalidateQueries({ queryKey: ["seo", slug] });
  }, [latestProduction, slug, qc]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["project", slug],
    queryFn: () => api.getProject(slug),
    enabled: !!slug,
    retry: isFullAutoRunning ? 2 : 1,
    refetchInterval: activeJob ? 2500 : false,
  });

  const fullAutoMut = useMutation({
    mutationFn: () => api.triggerFullAuto(slug, { provider: imageProvider, subtitle_renderer: subtitle }),
    onSuccess: (res) => {
      setPendingJobId(res.job.id);
      showToast("Đã khởi động tự động hoàn thiện toàn bộ (Tạo ảnh + Xuất video)!", "info");
      qc.invalidateQueries({ queryKey: ["jobs"] });
      qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: (err) => showToast(`Chưa chạy được tự động: ${(err as Error).message}`, "error"),
  });

  useEffect(() => {
    if (data && titleInitSlug !== slug) {
      setTitleInput(data.project.meta?.title || data.slug);
      setTitleInitSlug(slug);
      const qp = searchParams.get("step");
      if (qp === "analysis" || qp === "scenes" || qp === "motion" || qp === "render" || qp === "review" || qp === "publish") {
        setWorkflowStep(qp);
      } else {
        setWorkflowStep(defaultStepFromStatus(data.review_status, data.has_output));
      }
    }
  }, [data, slug, titleInitSlug, searchParams]);

  const selectStep = (next: WorkflowStep) => {
    setWorkflowStep(next);
    const sp = new URLSearchParams(searchParams);
    sp.set("step", next);
    setSearchParams(sp, { replace: true });
    window.scrollTo({ top: 0 });
  };

  useEffect(() => {
    if (!pendingJob?.finished_at || lastTransition.current === pendingJob.id) return;
    lastTransition.current = pendingJob.id;
    setPendingJobId(undefined);
    if (
      pendingJob.project_slug === slug &&
      ["COMPLETED", "SUCCEEDED"].includes(pendingJob.status) &&
      (["render", "threads_render", "full_auto"].includes(pendingJob.stage || "") || pendingJob.kind === "full_auto")
    ) {
      setWorkflowStep("review");
      setSearchParams({ step: "review" }, { replace: true });
      window.scrollTo({ top: 0 });
    }
  }, [pendingJob, setSearchParams, slug]);

  const approveImages = useMutation({
    mutationFn: () => api.updateProjectReviewState(slug, { review_status: "visual_approved" }),
    onSuccess: (next) => {
      qc.setQueryData(["project", slug], next);
      selectStep("motion");
    },
    onError: (err) => showToast((err as Error).message, "error"),
  });

  const titleSaveMut = useMutation({
    mutationFn: (title: string) => api.patchProjectMeta(slug, { title }),
    onSuccess: () => {
      showToast("Đã cập nhật tiêu đề video.");
      qc.invalidateQueries({ queryKey: ["project", slug] });
      qc.invalidateQueries({ queryKey: ["projects"] });
    },
    onError: (err) => showToast(`Chưa đổi được tiêu đề: ${(err as Error).message}`, "error"),
  });

  const actionMut = useMutation({
    mutationFn: ({ stage }: { stage: "image" | "i2v" | "render" | "qa" }) =>
      api.triggerStage(slug, stage, {
        provider: stage === "image" ? imageProvider : undefined,
        subtitle_renderer: stage === "render" ? subtitle : "ass",
        lang: stage === "render" || stage === "qa" ? "vi" : undefined,
      }),
    onSuccess: (res, vars) => {
      setPendingJobId(res.job.id);
      const label =
        vars.stage === "render"
          ? "xuất video MP4 tiếng Việt"
          : vars.stage === "image"
            ? "tạo toàn bộ ảnh"
            : vars.stage === "qa"
              ? "kiểm tra chất lượng"
              : "chuẩn bị chuyển động";
      showToast(`Đã đưa yêu cầu ${label} vào Tiến trình chạy.`, "info");
      qc.invalidateQueries({ queryKey: ["jobs"] });
    },
    onError: (err) => showToast(`Chưa thực hiện được: ${(err as Error).message}`, "error"),
  });

  const locPatchMut = useMutation({
    mutationFn: (payload: { voice?: string; voiceRate?: string; bgm_volume_db?: number }) =>
      api.patchLocalization(slug, { lang: "vi", ...payload }),
    onSuccess: (_res, vars) => {
      qc.invalidateQueries({ queryKey: ["project", slug] });
      if (vars.voice) {
        showToast("Đã đổi giọng đọc.");
      } else if (vars.voiceRate) {
        showToast(`Đã chỉnh tốc độ đọc (${vars.voiceRate}).`);
      }
    },
    onError: (err) => showToast(`Chưa lưu được giọng đọc: ${(err as Error).message}`, "error"),
  });

  const batchImagesUploadMut = useMutation({
    mutationFn: (files: File[]) => api.uploadSceneImagesBatch(slug, files),
    onSuccess: (res) => {
      setRenderBust(Date.now());
      showToast(
        `Đã tự khớp và tải lên ${res.total_uploaded} ảnh${
          res.skipped.length > 0 ? ` (bỏ qua ${res.skipped.length} tệp không khớp tên)` : ""
        }.`
      );
      qc.invalidateQueries({ queryKey: ["project", slug] });
    },
    onError: (err) => showToast(`Lỗi tải ảnh hàng loạt: ${(err as Error).message}`, "error"),
  });

  const renderFourStepBar = (
    scriptDone: boolean,
    imgDone: number,
    imgTotal: number,
    videoDone: boolean,
    seoDone: boolean
  ) => {
    const pct = latestSlugJob?.progress_pct ?? (videoDone ? 100 : scriptDone ? 20 : 8);
    const steps = [
      { label: "1. Kịch bản", done: scriptDone, active: !scriptDone && isFullAutoRunning },
      {
        label: imgTotal > 0 ? `2. Tạo ảnh (${imgDone}/${imgTotal})` : "2. Tạo ảnh",
        done: imgTotal > 0 && imgDone >= imgTotal,
        active: scriptDone && imgDone < Math.max(1, imgTotal) && isFullAutoRunning,
      },
      { label: "3. Dựng video MP4", done: videoDone, active: imgTotal > 0 && imgDone >= imgTotal && !videoDone && isFullAutoRunning },
      { label: "4. Sẵn sàng đăng", done: videoDone && seoDone, active: videoDone && isFullAutoRunning },
    ];
    return (
      <div className="rounded-2xl bg-white border border-[#C7D2FE] p-4 space-y-3 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2 font-bold text-[#312E81]">
            <Loader2 className="w-4 h-4 text-[#4F46E5] motion-safe:animate-spin shrink-0" strokeWidth={2} />
            <span>Đang tự động sản xuất trọn gói — ảnh &amp; video sẽ tự hiện lên ngay khi xong</span>
          </div>
          <span className="font-bold text-[#4F46E5] tabular-nums">{pct}%</span>
        </div>
        <div className="w-full h-1.5 rounded-full bg-[#EEF2FF] overflow-hidden">
          <div
            className="h-full rounded-full bg-[#4F46E5] transition-all duration-300"
            style={{ width: `${Math.max(8, pct)}%` }}
          />
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
          {steps.map((s) => (
            <div
              key={s.label}
              className={`rounded-xl px-2.5 py-1.5 font-semibold flex items-center gap-1.5 border ${
                s.done
                  ? "bg-[#DCFCE7] border-[#BBF7D0] text-[#15803D]"
                  : s.active
                    ? "bg-[#EEF2FF] border-[#C7D2FE] text-[#4F46E5]"
                    : "bg-[#F8FAFC] border-[#E2E8F0] text-[#64748B]"
              }`}
            >
              {s.done ? (
                <Check className="w-3.5 h-3.5 shrink-0" strokeWidth={2.5} />
              ) : s.active ? (
                <Loader2 className="w-3.5 h-3.5 motion-safe:animate-spin shrink-0" strokeWidth={2} />
              ) : (
                <Clock className="w-3.5 h-3.5 shrink-0" strokeWidth={1.75} />
              )}
              <span className="truncate">{s.label}</span>
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (!data && isFullAutoRunning) {
    return (
      <div className="space-y-5">
        {renderFourStepBar(false, 0, 0, false, false)}
        <PageSkeleton variant="detail" />
        <ToastStack toasts={toasts} onDismiss={dismiss} />
      </div>
    );
  }

  if (isLoading) return <PageSkeleton variant="detail" />;
  if (error || !data) {
    return (
      <div className="space-y-4">
        <div className="px-4 py-3 rounded-xl bg-[#FEE2E2] text-[#B91C1C] text-sm">
          {isFullAutoFailed && latestSlugJob?.user_message_vi
            ? latestSlugJob.user_message_vi
            : `Không mở được dự án: ${(error as Error)?.message}`}
        </div>
        <Link to="/new" className="text-xs font-semibold text-[#4F46E5] hover:underline">
          ← Quay lại Tạo video mới
        </Link>
      </div>
    );
  }

  if (data.project.meta?.preset === "survival") {
    return <SurvivalReview detail={data} job={jobsQ.data?.jobs.find(j => j.project_slug === slug)} />;
  }
  const viLoc: LocalizationBlock | undefined = data.localizations?.vi;
  const voicePresets: VoicePreset[] = data.voice_presets?.vi ?? [
    { id: "vieneu:Hải Đăng", label: "Hải Đăng · Tự nhiên, rõ ràng" },
    { id: "vieneu:Adam bựa", label: "Adam · Vui nhộn, hài hước" },
    { id: "vieneu:Thiện Minh", label: "Thiện Minh · Kể chuyện trầm ấm" },
    { id: "vi-VN-HoaiMyNeural", label: "Hoài My · Nữ truyền cảm" },
  ];
  const speedPct = rateToSlider(viLoc?.voiceRate);

  const previewVideoUrl = viLoc?.output_url || data.output_url || null;
  const previewQa = viLoc?.qa_report || data.qa_report;
  const previewQaStatus = previewQa?.status ?? "pending";
  const outputMtime = data.lang_status?.vi?.mtime ?? 0;
  const needsRerender = Boolean(data.needs_rerender || data.lang_status?.vi?.needs_rerender);
  const unsplicedClipsCount =
    data.unspliced_clips_count ?? data.lang_status?.vi?.unspliced_clips_count ?? 0;
  const failedStageFinishedSec = latestStageJob?.finished_at
    ? Date.parse(latestStageJob.finished_at) / 1000
    : 0;
  const showStageFailureBanner = Boolean(
    isStageJobFailed &&
      latestStageJob &&
      (!outputMtime || !failedStageFinishedSec || failedStageFinishedSec >= outputMtime - 1)
  );

  const overallStatus = data.overall_qa_status || previewQaStatus;
  const overallBadge: { tone: BadgeTone; label: string } =
    needsRerender && Boolean(previewVideoUrl)
      ? {
          tone: "warning",
          label:
            unsplicedClipsCount > 0
              ? `Cần xuất lại (${unsplicedClipsCount} clip mới)`
              : "Cần xuất lại MP4",
        }
      : overallStatus === "passed"
        ? { tone: "success", label: "✓ Đạt chuẩn" }
        : overallStatus === "failed"
          ? { tone: "danger", label: "Cần sửa" }
          : overallStatus === "warning"
            ? { tone: "warning", label: "Cần xem lại" }
            : { tone: "neutral", label: "Bản nháp" };

  const qaSceneIds = new Set<string>();
  for (const id of previewQa?.creative?.weak_scene_ids ?? []) qaSceneIds.add(id);
  for (const iss of previewQa?.issues ?? []) {
    if (iss.scene_id) qaSceneIds.add(iss.scene_id);
    for (const id of iss.scene_ids ?? []) qaSceneIds.add(id);
  }

  const imageProvider = (data.project.pipeline?.image as { provider?: string } | undefined)?.provider || "auto";
  const busy = Boolean(activeJob || pendingJobId || actionMut.isPending || fullAutoMut.isPending ||
    approveImages.isPending || batchImagesUploadMut.isPending || locPatchMut.isPending);
  const anyOutputReady = Boolean(viLoc?.has_output || data.has_output);

  const imagesReadyCount = data.project.scenes.filter(s => s.render_source === "clip" ? s.has_clip : s.has_image).length;
  const totalScenesCount = data.project.scenes.length;
  const heroScenesCount = data.project.scenes.filter((s) => s.animate || s.visual?.mode === "i2v").length;
  const missingClips = data.project.scenes.filter(sc => sc.visual.mode === "i2v" && !sc.has_clip).length;
  const clipCount = data.project.scenes.filter(sc => sc.has_clip).length;
  const isThreadsProject = data.project.engine === "threads_gameplay";
  const threadsUrl = `/threads?project=${encodeURIComponent(slug)}`;
  const isCafe = Boolean(data.project.pipeline?.cafe || data.project.pipeline?.stage3d);
  const allReady = isCafe || isThreadsProject || (totalScenesCount > 0 && imagesReadyCount === totalScenesCount);
  const readyStep = defaultStepFromStatus(data.review_status, anyOutputReady);
  const selectedStep = workflowStep === "render" && readyStep === "motion" ? "render" : readyStep;
  const canApprove = anyOutputReady && !needsRerender && ["passed", "warning"].includes(previewQaStatus);
  const canPublish = canApprove && data.review_status === "approved" &&
    (previewQaStatus === "passed" || data.approved_qa_warning);
  const imgPct = totalScenesCount > 0 ? Math.min(100, Math.round((imagesReadyCount / totalScenesCount) * 100)) : 0;

  return (
    <div className="space-y-5">
      {/* Sticky Top Header + Fixed Step Bar (never pushed down by error banners) */}
      <div className="sticky top-0 z-30 -mx-2 px-2 pt-1 pb-2 bg-[var(--studio-bg)]/95 backdrop-blur-md space-y-2.5">
        <div className="studio-card px-4 py-2.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0 flex-1">
            <Link
              to="/videos"
              className="studio-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[13px] font-semibold shrink-0"
            >
              <ArrowLeft className="w-3.5 h-3.5" strokeWidth={1.85} />
              Dự án
            </Link>

            <input
              value={titleInput}
              onChange={(e) => setTitleInput(e.target.value)}
              onBlur={() => {
                const trimmed = titleInput.trim();
                if (trimmed && trimmed !== (data.project.meta?.title || data.slug)) {
                  titleSaveMut.mutate(trimmed);
                }
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") (e.target as HTMLInputElement).blur();
              }}
              aria-label="Tiêu đề video"
              className="min-w-0 flex-1 font-bold text-[16px] text-[var(--studio-title)] bg-transparent border border-transparent hover:border-[var(--studio-border)] focus:border-[var(--studio-accent)] focus:bg-[var(--studio-input)] rounded-lg px-2 py-1 focus:outline-none truncate"
            />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {data.project.generation_meta?.hook_score && (() => {
              const hs = data.project.generation_meta.hook_score;
              const tone =
                hs.score >= 75 || hs.passed
                  ? "success"
                  : hs.score >= 50
                  ? "warning"
                  : "danger";
              const label = hs.score >= 75 || hs.passed ? "Mở đầu: Rất cuốn" : "Nên chỉnh mở đầu";
              return <StatusBadge tone={tone} label={label} />;
            })()}

            {needsRerender && Boolean(previewVideoUrl) ? (
              <StatusBadge tone={overallBadge.tone} label={overallBadge.label} />
            ) : overallStatus === "passed" || overallStatus === "failed" ? (
              <StatusBadge tone={overallBadge.tone} label={overallBadge.label} />
            ) : null}
          </div>
        </div>

        {isThreadsProject ? (
          <nav aria-label="Quy trình Threads" className="flex flex-wrap gap-2 text-sm font-semibold">
            <Link to={threadsUrl} className="studio-btn-secondary rounded-lg px-3 py-2">Sửa thẻ Threads</Link>
            <button type="button" className="studio-btn-secondary rounded-lg px-3 py-2" disabled={busy}
              onClick={() => selectStep("render")}>Dựng video</button>
            <button type="button" className="studio-btn-secondary rounded-lg px-3 py-2" disabled={busy || !anyOutputReady}
              onClick={() => selectStep("review")}>Kiểm tra QA</button>
            <button type="button" className="studio-btn-secondary rounded-lg px-3 py-2" disabled={busy || !canPublish}
              onClick={() => selectStep("publish")}>Phát hành</button>
          </nav>
        ) : <WorkflowStepper
          activeStep={workflowStep || readyStep}
          onSelectStep={selectStep}
          readyStep={selectedStep}
          busy={busy || dirtyScenes.length > 0}
        />}
      </div>

      {(data.project.pipeline?.local_2d || previewQa?.production) && <ProductionTime key={slug} stats={previewQa} />}
      {(data.project.pipeline?.local_2d || data.project.scenes.some(s => s.shots?.length)) && workflowStep === "render" &&
        <Preflight key={JSON.stringify(data.project.scenes)} slug={slug} scenes={data.project.scenes}
          disabled={busy || dirtyScenes.length > 0} edit={(id, shot) => {
            setEditTarget({ id, shot });
            selectStep("scenes");
            requestAnimationFrame(() => document.getElementById("scene-card-" + id)?.scrollIntoView({ block: "center" }));
          }} />}
      {/* Live 4-step tracker when full_auto is running */}
      {isFullAutoRunning &&
        renderFourStepBar(true, imagesReadyCount, totalScenesCount, anyOutputReady, overallStatus === "passed")}

      {/* Friendly failure banner (placed BELOW sticky stepper) */}
      {isFullAutoFailed && latestSlugJob && (
        <div className="rounded-2xl border border-[var(--studio-danger)]/35 bg-[var(--studio-danger-soft)] p-4 space-y-2.5 text-[13px] text-[var(--studio-title)]">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-[var(--studio-danger)]" strokeWidth={2} />
              <div>
                <div className="font-semibold">
                  {latestSlugJob.user_message_vi || "Quá trình dựng tự động tạm dừng giữa chừng."}
                </div>
                {latestSlugJob.suggested_action && (
                  <div className="mt-0.5 text-[var(--studio-muted)]">{latestSlugJob.suggested_action}</div>
                )}
              </div>
            </div>
            <LoadingButton
              size="sm"
              variant="danger"
              loading={fullAutoMut.isPending}
              loadingText="Đang chạy tiếp..."
              icon={<RotateCcw className="w-3.5 h-3.5" strokeWidth={2} />}
              onClick={() => fullAutoMut.mutate()}
            >
              Chạy tiếp
            </LoadingButton>
          </div>
          {(latestSlugJob.error || latestSlugJob.logs) && (
            <Accordion title="Xem chi tiết kỹ thuật">
              <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-[var(--studio-muted)] max-h-36 overflow-y-auto">
                {[latestSlugJob.error, latestSlugJob.logs].filter(Boolean).join("\n\n")}
              </pre>
            </Accordion>
          )}
        </div>
      )}

      {/* Friendly Auto-QA & Stage Failure Box (placed cleanly BELOW sticky stepper) */}
      {(showStageFailureBanner || (workflowStep === "render" && previewQa?.status === "failed" && previewQa.issues.length > 0)) && !isFullAutoFailed && (
        <div className="rounded-2xl border border-[var(--studio-danger)]/30 bg-[var(--studio-danger-soft)] p-4 space-y-3 text-[13px] text-[var(--studio-title)]">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-2.5 min-w-0">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-[var(--studio-danger)]" strokeWidth={2} />
              <div className="space-y-1">
                <div className="font-semibold">
                  {previewQa?.issues?.[0]
                    ? formatQaIssueVi(previewQa.issues[0], data.project.scenes)
                    : latestStageJob?.user_message_vi || "Cần kiểm tra lại một chi tiết nhỏ trong bản dựng."}
                </div>
                {previewQa && previewQa.issues.length > 1 && (
                  <ul className="list-disc list-inside text-[12.5px] text-[var(--studio-muted)] space-y-0.5">
                    {previewQa.issues.slice(1).map((iss, idx) => (
                      <li key={idx}>{formatQaIssueVi(iss, data.project.scenes)}</li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-2 shrink-0">
              {!isThreadsProject && previewQa?.issues?.[0]?.scene_id && (
                <button
                  type="button"
                  onClick={() =>
                    document
                      .getElementById("scene-card-" + previewQa.issues[0].scene_id)
                      ?.scrollIntoView({ behavior: "smooth", block: "center" })
                  }
                  className="studio-btn-secondary px-3 py-1.5 rounded-xl text-[12.5px] font-semibold cursor-pointer"
                >
                  Đi tới {formatSceneNumber(previewQa.issues[0].scene_id, data.project.scenes)}
                </button>
              )}
              <LoadingButton
                size="sm"
                variant="soft"
                loading={actionMut.isPending || isRenderRunning}
                loadingText="Đang tự sửa & dựng lại..."
                icon={<Sparkles className="w-3.5 h-3.5" strokeWidth={2} />}
                onClick={() => actionMut.mutate({ stage: "render" })}
              >
                {isThreadsProject ? "Dựng lại" : "Tự sửa & Dựng lại"}
              </LoadingButton>
            </div>
          </div>
          {(latestStageJob?.error || latestStageJob?.logs) && (
            <Accordion title="Xem chi tiết kỹ thuật">
              <pre className="whitespace-pre-wrap break-words font-mono text-[11px] text-[var(--studio-muted)] max-h-36 overflow-y-auto">
                {[latestStageJob.error, latestStageJob.logs].filter(Boolean).join("\n\n")}
              </pre>
            </Accordion>
          )}
        </div>
      )}

      {/* Non-render background job indicator (hide on render step while rendering so there is ONLY 1 progress bar inside preview) */}
      {activeJob && !isFullAutoRunning && !(workflowStep === "render" && isRenderRunning) && (
        <div role="status" className="flex items-center gap-3 rounded-xl bg-[var(--studio-accent-soft)] border border-[var(--studio-accent-border)] text-[var(--studio-title)] px-4 py-3 text-[13.5px]">
          <Loader2 className="animate-spin h-4 w-4 text-[var(--studio-accent)]" />
          <span>
            {activeJob.stage === "image" ? "Đang tạo hình ảnh..." : ["render", "threads_render"].includes(activeJob.stage || "") ? "Đang dựng video..." :
              activeJob.stage === "qa" ? "Đang kiểm tra chất lượng..." : activeJob.stage === "seo" ? "Đang viết mô tả..." : "Đang chuẩn bị chuyển động..."}
          </span>
          <span className="ml-auto font-bold text-[var(--studio-accent)] tabular-nums">{activeJob.progress_pct}%</span>
        </div>
      )}

      {isThreadsProject && workflowStep !== "review" && workflowStep !== "publish" ? (
        <section className="studio-card p-5 space-y-4 max-w-xl mx-auto">
          <h2 className="text-lg font-semibold text-[var(--studio-title)]">{totalScenesCount} thẻ Threads</h2>
          {isRenderRunning ? (
            <div role="status" className="space-y-2">
              <p>Đang dựng video và đo QA · {latestRenderJob?.progress_pct ?? 0}%</p>
              <progress className="w-full accent-[var(--studio-accent)]" max={100} value={latestRenderJob?.progress_pct || 0} />
            </div>
          ) : (
            <div className="space-y-3">
              {needsRerender && <p className="text-[var(--studio-warning)]">Bản dựng cần cập nhật trước khi duyệt.</p>}
              <LoadingButton disabled={busy} onClick={() => actionMut.mutate({ stage: "render" })}>
                {anyOutputReady ? "Dựng lại video" : "Dựng video"}
              </LoadingButton>
              {anyOutputReady && !needsRerender && <button className="ml-3 text-[var(--studio-accent)]" onClick={() => selectStep("review")}>Xem video và QA</button>}
            </div>
          )}
        </section>
      ) : !workflowStep || workflowStep === "analysis" ? (
        <Suspense fallback={<PageSkeleton />}>
          <ContentAnalysisPanel
            key={slug}
            detail={data}
            onNotify={showToast}
            onProceedImages={() => {
              if (!allReady && imageProvider !== "manual") actionMut.mutate({ stage: "image" });
              selectStep("scenes");
            }}
            isBusy={busy}
          />
        </Suspense>
      ) : workflowStep === "review" ? (
        <RenderReviewPanel
          key={slug}
          detail={data}
          videoUrl={isRenderRunning || isFullAutoRunning ? null : previewVideoUrl}
          canApprove={canApprove && !busy}
          onCheckQa={() => actionMut.mutate({stage: "qa"})}
          renderBust={renderBust}
          onNotify={showToast}
          onGoBackEdit={() => isThreadsProject ? window.location.assign(threadsUrl) : selectStep("scenes")}
          onQuickRerender={() => actionMut.mutate({ stage: "render" })}
          onApproveAndPublish={() => selectStep("publish")}
          isRendering={busy}
        />
      ) : workflowStep === "publish" ? (
        <div className="max-w-2xl mx-auto space-y-4">
          {canPublish && !needsRerender ? (
            <YouTubePublishPanel
              key={slug}
              detail={data}
              canPublish={!busy}
              videoHash={previewQa?.video_sha256}
              onReview={() => selectStep("review")}
              onNotify={showToast}
            />
          ) : (
            <div className="rounded-2xl bg-white border border-[#E2E8F0] p-6 text-center space-y-3 text-xs text-[#64748B]">
              <div>{canApprove ? "Duyệt video trước khi đăng YouTube." : "Kiểm tra bản dựng và QA trước khi đăng."}</div>
              <button
                type="button"
                onClick={() => selectStep(anyOutputReady && !needsRerender ? "review" : allReady ? "render" : "scenes")}
                className="px-4 py-2 rounded-xl bg-[#4F46E5] text-white font-semibold"
              >
                {anyOutputReady && !needsRerender ? "Duyệt video" : allReady ? "Dựng video" : "Bổ sung ảnh"}
              </button>
            </div>
          )}
        </div>
      ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        <div className="lg:col-span-8 space-y-4">
          {workflowStep === "motion" ? (
            isCafe ? (
              <section className="studio-card p-5 space-y-2">
                <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">Góc quay &amp; chuyển động 3D</h2>
                <p className="text-[13.5px] text-[var(--studio-muted)] leading-relaxed">
                  Skill 3D tự động chọn góc máy (toàn cảnh, qua vai, cận cảnh biểu cảm) và chuyển động nhân vật 2D-on-3D khớp thời lượng giọng đọc. Bạn có thể chuyển sang bước <strong>Âm thanh &amp; dựng</strong> để chọn giọng VieNeu và xuất MP4.
                </p>
              </section>
            ) : data.project.pipeline?.local_2d || data.project.scenes.some(s => s.shots?.length) ?
              data.project.scenes.map((scene, i) => <div key={scene.id} className="studio-card p-4 space-y-3">
                <strong>Cảnh {i+1} · {scene.narration}</strong>
                <ShotStrip slug={slug} scene={scene} disabled={busy} onNotify={showToast} onChange={() => {}} />
              </div>) : <GoogleFlowPanel key={slug} detail={data} onNotify={showToast} />
          ) : workflowStep === "render" ? (
            <>

          <div className="studio-card p-5 space-y-4">
            <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">Giọng đọc và tốc độ</h2>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-end">
              <div>
                <label className="block text-[13px] font-medium text-[var(--studio-muted)] mb-1.5">
                  Giọng đọc tiếng Việt
                </label>
                <select
                  value={viLoc?.voice || "vieneu:Hải Đăng"}
                  onChange={(e) => locPatchMut.mutate({ voice: e.target.value })}
                  className="studio-input w-full px-3.5 py-2.5 text-[13.5px]"
                >
                  {voicePresets.filter(v => !(data.project.pipeline?.local_2d || isCafe) || v.id.startsWith("vieneu:")).map((v) => (
                    <option key={v.id} value={v.id}>
                      {formatVoiceLabel(v.id, v.label)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <div className="text-[13px] font-medium text-[var(--studio-muted)] mb-1.5">Tốc độ đọc</div>
                <div className="grid grid-cols-3 gap-1.5 p-1 rounded-xl bg-[var(--studio-input)] border border-[var(--studio-border)]">
                  {[
                    { pct: 0, label: "Chậm" },
                    { pct: 10, label: "Vừa · Khuyên dùng" },
                    { pct: 18, label: "Nhanh" },
                  ].map((opt) => {
                    const active =
                      opt.pct === 0 ? speedPct <= 5 : opt.pct === 10 ? speedPct > 5 && speedPct <= 14 : speedPct > 14;
                    return (
                      <button
                        key={opt.pct}
                        type="button"
                        onClick={() => locPatchMut.mutate({ voiceRate: `+${opt.pct}%` })}
                        className={`px-2 py-2 rounded-lg text-[12.5px] font-semibold transition-all cursor-pointer ${
                          active
                            ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)] border border-[var(--studio-border-strong)]"
                            : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                        }`}
                      >
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            <label className="block text-xs font-semibold text-[#334155]">Âm lượng nhạc nền
              <select className="ml-2 rounded-lg border bg-white p-2" value={data.project.audio?.bgm_volume_db ?? -19}
                onChange={e => locPatchMut.mutate({ bgm_volume_db: Number(e.target.value) })}>
                {Array.from({ length: 35 }, (_, i) => i - 40).map(db => <option key={db} value={db}>{db} dB</option>)}
              </select>
            </label>
            <Accordion title="Tùy chọn dựng nâng cao">
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <select
                  value={subtitle}
                  onChange={(e) => setSubtitle(e.target.value as "ass" | "remotion")}
                  aria-label="Kiểu dựng phụ đề"
                  className="px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] text-xs text-[#334155]"
                >
                  <option value="ass">Phụ đề tiêu chuẩn (nhanh)</option>
                  <option value="remotion">Phụ đề hiệu ứng nâng cao</option>
                </select>
                <LoadingButton
                  size="sm"
                  variant="secondary"
                  loading={actionMut.isPending}
                  icon={<Film className="w-3.5 h-3.5" strokeWidth={1.75} />}
                  onClick={() => actionMut.mutate({ stage: "i2v" })}
                >
                  Chuẩn bị chuyển động video
                </LoadingButton>
                <LoadingButton
                  size="sm"
                  variant="secondary"
                  loading={actionMut.isPending}
                  icon={<CheckCircle2 className="w-3.5 h-3.5 text-[#15803D]" strokeWidth={1.75} />}
                  onClick={() => actionMut.mutate({ stage: "qa" })}
                >
                  Kiểm tra lại chất lượng
                </LoadingButton>
              </div>
            </Accordion>
          </div>

          <div className="rounded-2xl border bg-white border-[#E2E8F0] p-4 space-y-3">
            <h2 className="text-sm font-bold">Xem thử từng cảnh</h2>
            <p className="text-xs text-[#64748B]">Nghe giọng đọc, kiểm tra phụ đề và chuyển động ở từng cảnh trước khi dựng.</p>
          </div>
            </>
          ) : data.project.pipeline?.stage3d ? (
            <Suspense fallback={<p>Đang tải cảnh…</p>}><StageEditor slug={slug} scenes={data.project.scenes} disabled={busy} shots={previewQa?.director?.shot_map} onRender={()=>{selectStep("render");actionMut.mutate({stage:"render"});}} /></Suspense>
          ) : isCafe ? (
            <div className="studio-card p-5 space-y-2">
              <h2 className="font-bold text-sm text-[var(--studio-title)]">Hình ảnh &amp; bối cảnh 3D</h2>
              <p className="text-[13px] text-[var(--studio-muted)] leading-relaxed">
                Hình ảnh và bối cảnh 3D được dựng tự động trên máy (0đ) theo từng cảnh. Bạn có thể rà soát lại lời thoại bên dưới rồi bấm <strong>Tiếp tục</strong>.
              </p>
            </div>
          ) : (
            <div className="rounded-2xl bg-white border border-[#E2E8F0] p-5 space-y-3.5">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-bold text-sm">Hình ảnh các cảnh</h2>
                <span className="text-xs font-bold text-[#475569]">{imagesReadyCount}/{totalScenesCount} cảnh · {imgPct}%</span>
              </div>
              <div className="h-2 rounded-full bg-[#F1F5F9] overflow-hidden">
                <div className="h-full bg-[#4F46E5]" style={{ width: imgPct + "%" }} />
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {imageProvider !== "manual" && (
                  <LoadingButton
                    size="sm"
                    variant={allReady ? "secondary" : "primary"}
                    loading={busy}
                    onClick={() => actionMut.mutate({ stage: "image" })}
                  >
                    {allReady ? "Tạo lại ảnh" : "Tạo ảnh còn thiếu"}
                  </LoadingButton>
                )}
                <input ref={batchUploadRef} type="file" multiple accept="image/png,image/jpeg,image/webp"
                  className="hidden" onChange={e => {
                    const files = Array.from(e.target.files ?? []);
                    if (files.length) batchImagesUploadMut.mutate(files);
                    e.target.value = "";
                  }} />
                <LoadingButton size="sm" variant="secondary" loading={batchImagesUploadMut.isPending}
                  disabled={busy} onClick={() => batchUploadRef.current?.click()}>Tải ảnh từ máy</LoadingButton>
                <a href={api.getProjectPromptsExportUrl(slug)} download className="text-xs font-semibold text-[#4F46E5]">Tải mô tả ảnh</a>
              </div>
              <div className="grid grid-cols-3 sm:grid-cols-5 gap-2">
                {data.project.scenes.map((sc, i) => (
                  <button type="button" key={sc.id} onClick={() => document.getElementById("scene-card-" + sc.id)?.scrollIntoView({ block: "center" })}
                    className="rounded-lg overflow-hidden bg-[#F1F5F9] text-xs text-center">
                    {sc.image_url ? <img src={sc.image_url + "?v=" + renderBust} alt={"Cảnh " + (i + 1)} className="w-full aspect-[9/16] object-contain" /> :
                      <div className="aspect-[9/16] grid place-items-center text-[#64748B]">{sc.has_clip ? "Có clip" : "Thiếu ảnh"}</div>}
                    <div className="py-1">Cảnh {i+1}{data.image_review?.[sc.id]?.passed === false ? " · Kiểm tra" : ""}</div>
                    {data.image_review?.[sc.id]?.qa_skipped && <div className="pb-1 text-amber-700">Cần xem thủ công</div>}
                  </button>
                ))}
              </div>
              {Object.entries(data.image_review ?? {}).map(([id, result]) =>
                result.passed === false && <p key={id} className="text-xs text-amber-800">{id} · {result.defects?.join(" · ")}</p>
              )}
              {Object.keys(data.project.character_profiles ?? {}).length > 0 && (
                <Accordion title="Đối chiếu nhân vật giữa các cảnh">
                  {Object.entries(data.project.character_profiles ?? {}).map(([id, profile]) => (
                    <div key={id} className="text-xs py-2 leading-relaxed text-[#475569]">
                      <strong>{profile.name || id}</strong> · {[profile.appearance, profile.hair, profile.outfit, profile.accessories].filter(Boolean).join(" · ")}
                    </div>
                  ))}
                </Accordion>
              )}
            </div>
          )}
          {workflowStep !== "motion" && !data.project.pipeline?.stage3d && data.project.scenes.map((sc, idx) => {
            const locEntry = viLoc?.scenes_text?.[sc.id];
            const locNarration = locEntry?.narration ?? sc.narration ?? "";
            const locSub = locEntry?.subtitle_text ?? "";
            const locHw = highlightsToString(locEntry?.highlight_words ?? sc.highlight_words);
            return (
              <SceneCard
                key={slug + sc.id}
                slug={data.slug}
                index={idx + 1}
                scene={sc}
                initialShot={editTarget?.id === sc.id ? editTarget.shot : undefined}
                localizedNarration={locNarration}
                localizedSubtitle={locSub}
                localizedHighlights={locHw}
                subtitleRenderer={subtitle}
                hasQaIssue={qaSceneIds.has(sc.id)}
                onDirty={onDirty}
                integrated={data.project.render_mode === "integrated_ai"}
                local2d={data.project.pipeline?.local_2d === true}
                isStickmanProject={
                  data.project.composite_mode === "stickman_2d_over_3d_bg" ||
                  data.project.style_ref === "stickman_2d_on_3d"
                }
                stickmanCast={data.project.stickman_cast ?? []}
                voicePresets={voicePresets}
                onNotify={showToast}
              />
            );
          })}
        </div>
        <aside className="lg:col-span-4 lg:sticky lg:top-24 space-y-3 rounded-2xl bg-white border border-[#E2E8F0] p-5">
          <h2 className="text-sm font-bold">{workflowStep === "scenes" ? "Duyệt hình ảnh" : workflowStep === "motion" ? "Chuyển động" : "Dựng video"}</h2>
          <p className="text-xs leading-relaxed text-[#475569]">
            {workflowStep === "scenes" ? (allReady ? "Kiểm tra nhân vật, bối cảnh và đạo cụ giữa các cảnh." : "Còn thiếu ảnh hoặc clip cho " + (totalScenesCount - imagesReadyCount) + " cảnh.") :
              heroScenesCount + " cảnh ưu tiên · " + clipCount + " clip đã gắn · " + (totalScenesCount - clipCount) + " cảnh dùng camera."}
          </p>
          {dirtyScenes.length > 0 && <p className="text-xs text-amber-800">Lưu các cảnh đã sửa trước khi tiếp tục.</p>}
          {workflowStep === "scenes" ? (
            <LoadingButton className="w-full" disabled={!allReady || busy || dirtyScenes.length > 0} onClick={() => isCafe ? selectStep("motion") : approveImages.mutate()}>
              Duyệt ảnh → Chuyển động
            </LoadingButton>
          ) : workflowStep === "motion" ? (
            <>
              <p className="text-[13px] text-[var(--studio-muted)] leading-relaxed">
                {isCafe ? "Chuyển động được dựng trên máy theo thời lượng lời thoại." : "Hệ thống tự tạo chuyển động cho mỗi cảnh. Bạn có thể bổ sung clip AI."}
              </p>
              <LoadingButton className="w-full" disabled={busy || !allReady} onClick={() => selectStep("render")}>
                Tiếp tục → Âm thanh &amp; dựng
              </LoadingButton>
              <LoadingButton variant="secondary" className="w-full" disabled={busy} onClick={() => selectStep("scenes")}>Quay lại sửa ảnh</LoadingButton>
            </>
          ) : (
            <>
            {needsRerender && !isRenderRunning && Boolean(previewVideoUrl) && (
              <div className="rounded-xl bg-[#FEF3C7] border border-[#F59E0B]/50 px-3 py-2.5 text-[11.5px] text-[#78350F] space-y-1">
                <div className="font-bold">
                  {unsplicedClipsCount > 0
                    ? `Chưa ghép ${unsplicedClipsCount} clip chuyển động mới vào video bên dưới`
                    : "Video bên dưới là bản cũ trước khi cập nhật cảnh"}
                </div>
                <div className="text-[#92400E]">
                  Bấm <strong>Xuất video MP4</strong> bên dưới để ghép toàn bộ clip mới vào thành phẩm.
                </div>
              </div>
            )}

            {isRenderRunning ? (
              <div className="mx-auto w-full max-w-[260px] aspect-[9/16] rounded-2xl bg-[var(--studio-input)] border border-[var(--studio-border-strong)] p-5 flex flex-col items-center justify-center text-center gap-3 text-[var(--studio-title)]">
                <Loader2 className="w-8 h-8 text-[var(--studio-accent)] motion-safe:animate-spin" strokeWidth={2} />
                <div className="text-[13.5px] font-semibold leading-snug">
                  Đang dựng video MP4 ({latestRenderJob?.progress_pct ?? 10}%)
                </div>
                <div className="w-full h-1.5 rounded-full bg-[var(--studio-surface-2)] overflow-hidden">
                  <div
                    className="h-full rounded-full bg-[var(--studio-accent)] transition-all duration-300"
                    style={{ width: `${Math.max(10, latestRenderJob?.progress_pct ?? 10)}%` }}
                  />
                </div>
                <div className="text-[12px] text-[var(--studio-muted)] leading-relaxed">
                  Vui lòng đợi trong giây lát, trình phát sẽ tự hiện lại khi dựng xong.
                </div>
              </div>
            ) : previewVideoUrl ? (
              <div className="mx-auto w-full max-w-[252px] aspect-[9/16] rounded-2xl overflow-hidden bg-black border border-[#E2E8F0] shadow-xs">
                <video
                  key={`${previewVideoUrl}-${outputMtime}-${data.lang_status?.vi?.file_size ?? 0}-${latestRenderJob?.finished_at ?? ""}-${renderBust}`}
                  src={`${previewVideoUrl}${previewVideoUrl.includes("?") ? "&" : "?"}v=${encodeURIComponent(`${outputMtime}_${data.lang_status?.vi?.file_size ?? 0}_${latestRenderJob?.finished_at ?? ""}_${renderBust}`)}`}
                  controls
                  playsInline
                  className="w-full h-full object-cover"
                />
              </div>
            ) : (
              <div className="aspect-[9/16] max-h-60 mx-auto rounded-xl bg-[#F8FAFC] border border-dashed border-[#CBD5E1] flex items-center justify-center text-xs text-[#64748B] text-center px-5">
                Chưa có video thành phẩm. Bấm nút bên dưới để dựng video hoàn chỉnh.
              </div>
            )}

            {previewQa?.loudness?.integrated_lufs != null && (
              <p className="text-xs text-slate-600">
                Âm lượng bản xuất {previewQa.loudness.integrated_lufs} LUFS
                {previewQa.loudness.true_peak_dbtp != null && ` · Đỉnh ${previewQa.loudness.true_peak_dbtp} dBTP`}
              </p>
            )}
            {previewQa?.director && <div className="text-sm">
              {previewQa.director.planned_shots} shot · {new Set(previewQa.director.cameras).size} góc máy · Trung vị {previewQa.director.median_sec}s · Mục tiêu {previewQa.director.target_sec}s
              {previewQa.director.flags.map(f=><p key={f}>{f}</p>)}
            </div>}
            {previewQa && previewQa.issues.length > 0 && (
              <Accordion title={`Xem ${previewQa.issues.length} lưu ý kiểm tra`}>
                <div className="space-y-2 pt-1 text-xs">
                  {previewQa.issues.map((iss, idx) => (
                    <div
                      key={idx}
                      className={`p-2.5 rounded-lg border ${
                        iss.severity === "failed"
                          ? "bg-[#FEE2E2] border-[#FECACA] text-[#B91C1C]"
                          : "bg-[#FEF3C7] border-[#FDE68A] text-[#B45309]"
                      }`}
                    >
                      <div className="font-semibold">
                        {iss.type === "missing_sfx_anchor"
                          ? `Không tìm thấy mốc âm thanh trong ${iss.scene_id} (${iss.anchors?.join(", ")})`
                          : iss.type}
                      </div>
                      {iss.start != null && (
                        <div className="opacity-80">
                          Thời điểm: {iss.start.toFixed(1)}s{iss.end != null ? ` – ${iss.end.toFixed(1)}s` : ""}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </Accordion>
            )}

            <LoadingButton
              disabled={!allReady || busy || dirtyScenes.length > 0}
              loading={actionMut.isPending || isRenderRunning}
              loadingText={
                isRenderRunning
                  ? `Đang xuất video MP4 (${latestRenderJob?.progress_pct ?? 0}%)...`
                  : "Đang xếp hàng xuất..."
              }
              icon={<Film className="w-4 h-4" strokeWidth={1.75} />}
              className="w-full"
              onClick={() => actionMut.mutate({ stage: "render" })}
            >
              {unsplicedClipsCount > 0
                ? `Ghép ${unsplicedClipsCount} clip & Xuất MP4`
                : needsRerender && Boolean(previewVideoUrl)
                  ? "Xuất lại video MP4"
                  : "Xuất video MP4"}
            </LoadingButton>

            <div className="flex items-center justify-center gap-4 text-xs">
              {previewVideoUrl && !isRenderRunning && (
                <a
                  href={`${previewVideoUrl}${previewVideoUrl.includes("?") ? "&" : "?"}v=${encodeURIComponent(`${outputMtime}_${data.lang_status?.vi?.file_size ?? 0}_${latestRenderJob?.finished_at ?? ""}_${renderBust}`)}`}
                  download={viLoc?.output_url ? `${data.slug}_vi.mp4` : `${data.slug}.mp4`}
                  className="font-semibold text-[#4F46E5] hover:underline"
                >
                  Tải video (.mp4)
                </a>
              )}
              {viLoc?.subtitle_srt_url && (
                <a
                  href={viLoc.subtitle_srt_url}
                  download={`${data.slug}_vi.srt`}
                  className="font-semibold text-[#4F46E5] hover:underline"
                >
                  Tải phụ đề (.srt)
                </a>
              )}
            </div>
            {anyOutputReady && !needsRerender && <LoadingButton variant="secondary" disabled={busy || dirtyScenes.length > 0} className="w-full"
              onClick={() => selectStep("review")}>Xem bản dựng → Duyệt video</LoadingButton>}
            </>
          )}
        </aside>
      </div>
      )}

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}

function YouTubePublishPanel({
  detail,
  canPublish,
  videoHash,
  onReview,
  onNotify,
}: {
  detail: ProjectDetail;
  canPublish: boolean;
  videoHash?: string;
  onReview: () => void;
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const { slug, seo, project } = detail;
  const metadata = detail.localizations?.vi?.metadata;
  const title = (project.meta?.title || seo?.selected_title || metadata?.title || slug).trim().slice(0, 100);
  const channelsQ = useQuery({ queryKey: ["youtube-channels"], queryFn: api.listYouTubeChannels });
  const [selection, setSelection] = useState<import("../types").ChannelSelection | null>(null);
  const [params, setParams] = useSearchParams();
  const channelId = params.get("channel") || "";
  const [mode, setMode] = useState<"private_draft" | "unlisted" | "scheduled" | "public">("private_draft");
  const [date, setDate] = useState("");
  const [hour, setHour] = useState("");
  const [minute, setMinute] = useState("00");
  const [modalState, setModalState] = useState<PublishModalState | null>(null);

  const channels = channelsQ.data?.channels ?? [];
  const selectedChannel = channels.find(c => c.id === channelId) || (!channelId ? channels[0] : undefined);
  const schedules = useQuery({
    queryKey: ["schedules", slug],
    queryFn: () => api.listSchedules(slug),
    refetchInterval: 4000,
  });
  const published = schedules.data?.schedules.find(s => s.channel_id === selectedChannel?.id &&
    s.status === "UPLOADED" && s.youtube_video_id);
  const currentSchedule = schedules.data?.schedules.find(s => s.channel_id === selectedChannel?.id &&
    (s.status === "UPLOADING" || (s.status === "FAILED" && s.idempotency_key)));
  const previousAttempt = schedules.data?.schedules.find(s => s.channel_id === selectedChannel?.id &&
    s.status === "FAILED" && !s.idempotency_key && s.approved_video_sha256 === (videoHash ?? ""));
  const sameVideo = Boolean(videoHash && published?.approved_video_sha256 === videoHash);
  const canSchedule = Boolean(selectedChannel?.can_schedule ?? selectedChannel?.is_verified_audit);
  const scheduling = canSchedule && mode === "scheduled";
  const scheduledAt = scheduling ? youtubeSchedule(date, hour, minute) : "";
  const past = Boolean(scheduledAt && Date.parse(scheduledAt + "+07:00") <= Date.now());
  const today = new Date(Date.now() + 7 * 3600000).toISOString().slice(0, 10);
  const uploadBlocked = !canPublish || !selectedChannel?.id || selectedChannel.status !== "ACTIVE" ||
    (scheduling && (!scheduledAt || past)) ||
    sameVideo || Boolean(currentSchedule) || !schedules.data;
  const syncVideo = useMutation({
    mutationFn: () => api.syncYouTubeChannelVideos(selectedChannel!.id),
    onSuccess: res => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
      qc.invalidateQueries({ queryKey: ["youtube-channels"] });
      onNotify("Đã cập nhật " + res.updated + "/" + res.checked + " video.", "success");
    },
    onError: err => onNotify(err.message, "error"),
  });

  const buildPayload = () => ({
    project_slug: slug,
    channel_id: selectedChannel?.id || "",
    language: "vi" as const,
    title,
    description: seo?.description ?? metadata?.description ?? "",
    tags: seo?.tags ?? metadata?.tags ?? [],
    mode: canSchedule ? mode : "private_draft",
    scheduled_at: scheduledAt || null,
    timezone: "Asia/Ho_Chi_Minh",
    allow_qa_override: Boolean(detail.approved_qa_warning),
    first_comment_text: detail.first_comment_text ?? seo?.pinned_comment ?? "",
    auto_sync_multichannel: selection ? Boolean(canSchedule && mode !== "private_draft" && selection.targets.length) : undefined,
    sync_targets: selection?.targets,
    tiktok_caption: selection?.tiktok_caption,
    facebook_caption: selection?.facebook_caption,
  });

  const uploadNowMut = useMutation({
    mutationFn: () => api.uploadToYouTube(buildPayload()),
    onSuccess: (res) => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setModalState({
        phase: "uploading",
        title: res.schedule.title,
        channelTitle: selectedChannel?.title || "Kênh YouTube",
        scheduleId: res.schedule.id,
        jobId: res.job.id,
        mode: res.schedule.mode,
        scheduledAt: res.schedule.scheduled_at,
        warning: res.warning,
        progressPct: 12,
      });
    },
    onError: (err) => {
      qc.invalidateQueries({ queryKey: ["schedules"] });
      setModalState({
        phase: "failed",
        title,
        channelTitle: selectedChannel?.title || "Kênh YouTube",
        userMessageVi: (err as Error).message,
        suggestedAction: "Kiểm tra kênh, giờ công khai và trạng thái tải lên.",
      });
    },
  });

  const handleRetryUpload = async (scheduleId: string) => {
    try {
      const res = await api.uploadScheduleNow(scheduleId);
      qc.invalidateQueries({ queryKey: ["schedules"] });
      qc.invalidateQueries({ queryKey: ["jobs"] });
      setModalState({
        phase: "uploading",
        title: res.schedule.title,
        channelTitle: selectedChannel?.title || "Kênh YouTube",
        scheduleId: res.schedule.id,
        jobId: res.job.id,
        mode: res.schedule.mode,
        scheduledAt: res.schedule.scheduled_at,
        progressPct: 12,
      });
    } catch (err) {
      onNotify(`Chưa thử lại được: ${(err as Error).message}`, "error");
    }
  };

  return (
    <div className="studio-card p-5 space-y-4">
      <div className="flex items-center justify-between gap-2">
        <h2 className="font-bold text-base text-[var(--studio-title)]">Đăng lên YouTube</h2>
        <button type="button" onClick={onReview} className="text-xs font-semibold text-[var(--studio-accent)]">
          Duyệt lại video
        </button>
      </div>

      {channelsQ.isPending ? (
        <p role="status" className="text-sm text-[var(--studio-muted)]">Đang tải kênh YouTube…</p>
      ) : channelsQ.isError ? (
        <p role="alert" className="text-sm text-[var(--studio-danger)]">{channelsQ.error.message}</p>
      ) : channels.length > 0 ? (
        <div className="space-y-2">
          {channels.map((c) => {
            const checked = selectedChannel?.id === c.id;
            return (
              <button
                key={c.id}
                type="button"
                aria-pressed={checked}
                onClick={() => {
                  if (checked) return;
                  setParams({ step: "publish", channel: c.id }, { replace: true });
                  setMode("private_draft");
                }}
                className={`w-full rounded-xl border px-3 py-2.5 flex items-center gap-2.5 transition-colors ${
                  checked
                    ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)]"
                    : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] hover:border-[#CBD5E1]"
                }`}
              >
                <span
                  className={`w-4 h-4 rounded-full border flex items-center justify-center shrink-0 ${
                    checked ? "bg-[#4F46E5] border-[var(--studio-accent)] text-white" : "bg-[var(--studio-surface)] border-[#CBD5E1]"
                  }`}
                >
                  {checked && <Check className="w-2.5 h-2.5" strokeWidth={3} />}
                </span>
                {c.avatar_url ? (
                  <img
                    src={c.avatar_url}
                    alt={c.title}
                    className="w-6 h-6 rounded-full object-cover shrink-0"
                  />
                ) : (
                  <div className="w-6 h-6 rounded-full bg-[var(--studio-surface)] text-[var(--studio-accent)] text-[10px] font-bold flex items-center justify-center shrink-0">
                    {(c.title || "YT").slice(0, 2).toUpperCase()}
                  </div>
                )}
                <span className="text-xs font-bold text-[var(--studio-title)] truncate">{c.title}</span>
                <span className="ml-auto text-[11px] text-[var(--studio-muted)]">{c.status !== "ACTIVE" ? "Cần kết nối lại" :
                  (c.can_schedule ?? c.is_verified_audit) ? "Còn " + c.quota_remaining + " điểm API" : "Chỉ riêng tư"}</span>
              </button>
            );
          })}
        </div>
      ) : (
        <div className="rounded-xl border border-dashed border-[#CBD5E1] bg-[var(--studio-surface-2)] p-3 text-xs text-[var(--studio-muted)]">
          Chưa kết nối kênh YouTube. <Link to="/settings" className="font-semibold text-[var(--studio-accent)]">Kết nối kênh</Link>
        </div>
      )}

      {channels.length > 0 && channelId && !selectedChannel && <p className="text-xs text-[var(--studio-warning)]">Chọn lại kênh để tiếp tục.</p>}
      {selectedChannel?.status === "ACTIVE" && !sameVideo && !currentSchedule && (
        <div className="space-y-4">
          <label className="block text-sm font-semibold text-[var(--studio-text)]">
            Chế độ đăng
            <select
              value={canSchedule ? mode : "private_draft"}
              onChange={e => setMode(e.target.value as typeof mode)}
              className="studio-input mt-1.5 w-full px-3 py-2.5 font-normal"
            >
              <option value="private_draft">Riêng tư trên YouTube</option>
              {canSchedule && <>
                <option value="public">Công khai ngay</option>
                <option value="unlisted">Không công khai</option>
                <option value="scheduled">Hẹn giờ trên YouTube</option>
              </>}
            </select>
          </label>

          {scheduling && (
            <fieldset className="space-y-2">
              <legend className="text-sm font-semibold text-[var(--studio-text)]">Giờ công khai tại Việt Nam (GMT+7)</legend>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
                <label className="col-span-2">
                  Ngày
                  <input type="date" min={today} value={date} onChange={e => setDate(e.target.value)}
                    className="studio-input mt-1 w-full min-w-0 px-3 py-2.5" />
                </label>
                <label>
                  Giờ
                  <select value={hour} onChange={e => {
                    setHour(e.target.value);
                    if (e.target.value === "24") setMinute("00");
                  }} className="studio-input mt-1 w-full px-3 py-2.5">
                    <option value="">Chọn giờ</option>
                    {Array.from({ length: 25 }, (_, i) => <option key={i}>{String(i).padStart(2, "0")}</option>)}
                  </select>
                </label>
                <label>
                  Phút
                  <select value={minute} disabled={hour === "24"} onChange={e => setMinute(e.target.value)}
                    className="studio-input mt-1 w-full px-3 py-2.5">
                    {Array.from({ length: 60 }, (_, i) => <option key={i}>{String(i).padStart(2, "0")}</option>)}
                  </select>
                </label>
              </div>
              {past ? (
                <p role="alert" className="text-sm text-[var(--studio-danger)]">Chọn giờ công khai trong tương lai.</p>
              ) : (
                <p role="status" className="text-sm text-[var(--studio-muted)]">
                  {scheduledAt
                    ? <>YouTube sẽ công khai video lúc <strong className="text-[var(--studio-title)]">{vnTime(scheduledAt + "+07:00")}</strong>.</>
                    : "Chọn ngày và giờ công khai. 24:00 là 00:00 ngày hôm sau."}
                </p>
              )}
            </fieldset>
          )}
        </div>
      )}
      {published && (
        <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-3 text-xs space-y-2">
          <p className="font-semibold">{published.approved_video_sha256 && !sameVideo ? "Bản trước" : "Đã tải lên"} · {published.title}</p>
          <YouTubeStatus video={published} />
          {published.error && <p className="text-[var(--studio-warning)]">{published.error}</p>}
          <div className="flex gap-3 flex-wrap text-[var(--studio-accent)] font-semibold">
            <button type="button" onClick={() => syncVideo.mutate()} disabled={syncVideo.isPending}>
              {syncVideo.isPending ? "Đang đồng bộ…" : "Cập nhật trạng thái"}
            </button>
            <a href={`https://studio.youtube.com/video/${encodeURIComponent(published.youtube_video_id!)}/edit`}
              target="_blank" rel="noopener noreferrer">Mở YouTube Studio</a>
          </div>
        </div>
      )}
      {currentSchedule && (
        <div className="rounded-xl bg-[var(--studio-accent-soft)] p-3 text-xs space-y-2">
          <YouTubeStatus video={currentSchedule} />
          {currentSchedule.error && <p className="text-[var(--studio-warning)]">{currentSchedule.error}</p>}
          {currentSchedule.idempotency_key && currentSchedule.status === "FAILED" && <p>Kiểm tra YouTube Studio trước khi tải lại.</p>}
        </div>
      )}
      {previousAttempt && !sameVideo && !currentSchedule && <p className="text-xs text-[var(--studio-warning)]">{previousAttempt.error}</p>}
      <div className="flex items-center gap-3 flex-wrap">
        <LoadingButton className="flex-1" loading={uploadNowMut.isPending} disabled={uploadBlocked}
          icon={<UploadCloud size={16} />} onClick={() => uploadNowMut.mutate()}>
          {sameVideo ? "Bản này đã tải lên" : scheduling
            ? "Tải lên và hẹn giờ" : "Tải lên YouTube"}
        </LoadingButton>
        <Link to={`/videos?filter=all&channel=${encodeURIComponent(selectedChannel?.id ?? "")}`}
          className="text-xs font-semibold text-[var(--studio-accent)]">Theo dõi video</Link>
      </div>

      <Accordion title="Đồng bộ sang nền tảng khác">
        <MultichannelSyncCard
          slug={slug}
          selection={selection}
          onChange={setSelection}
          videoHash={videoHash}
          canSchedule={canSchedule && mode !== "private_draft"}
          published={sameVideo ? published : undefined}
          onNotify={onNotify}
        />
      </Accordion>

      <PublishResultModal
        state={modalState}
        onChangeState={setModalState}
        onClose={() => setModalState(null)}
        onRetry={handleRetryUpload}
      />
    </div>
  );
}
