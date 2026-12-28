import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  Copy,
  Download,
  HelpCircle,
  Image as ImageIcon,
  Loader2,
  Trash2,
  UploadCloud,
  X,
} from "lucide-react";
import { api } from "../api";
import type { ProjectDetail, SceneItem } from "../types";
import { Accordion } from "./Accordion";
import { LoadingButton } from "./LoadingUI";
import { StatusBadge } from "./StatusBadge";
import type { ToastTone } from "./Toast";

type FlowFilter = "hero" | "all";

interface PendingClipMap {
  file: File;
  targetSceneId: string;
  confidence: number;
  method: "filename" | "visual" | "unmatched" | "pending";
  thumbnailUrl: string;
  reason: string;
}

function formatFlowVideoPrompt(raw: string, sc?: SceneItem): string {
  const pro = (sc as (SceneItem & { flow_pro_prompt?: string }) | undefined)?.flow_pro_prompt?.trim();
  if (pro) return pro;
  const cleaned = (raw || "").trim();
  if (!cleaned) return "";
  if (/1\)\s*FIRST-FRAME LOCK/i.test(cleaned)) return cleaned;
  const motion = sc?.motion || "slow_zoom_in";
  return (
    "1) FIRST-FRAME LOCK: Vertical 9:16 2D flat cel-shaded cartoon animation, locked strictly to the uploaded first frame (preserve exact round white stickman head, thick black outline, round black glasses, orange hoodie). " +
    `2) ACTION & MOTION: ${cleaned}. ` +
    `3) CAMERA: Smooth ${motion.replace(/_/g, " ")} keeping steady horizon. ` +
    "4) CONSTRAINTS: Strictly NO morphing limbs, NO realistic human fingers, NO extra characters entering frame, NO floating subtitles, NO gibberish text, NO watermarks."
  );
}

function loadCopiedMap(slug: string): Record<string, boolean> {
  try {
    const raw = window.localStorage.getItem(`tuanmeo_flow_copied_${slug}`);
    return raw ? (JSON.parse(raw) as Record<string, boolean>) : {};
  } catch {
    return {};
  }
}

function saveCopiedMap(slug: string, map: Record<string, boolean>) {
  try {
    window.localStorage.setItem(`tuanmeo_flow_copied_${slug}`, JSON.stringify(map));
  } catch {
    // ignore storage quota errors
  }
}

function stripViAccents(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d")
    .replace(/Đ/g, "D");
}

function guessSceneId(fileName: string, scenes: SceneItem[]): string | null {
  const stem = stripViAccents(fileName.replace(/\.[^.]+$/, "")).toLowerCase().trim();
  if (!stem) return null;
  const exact = scenes.find((s) => s.id === stem);
  if (exact) return exact.id;
  const m =
    stem.match(/^(?:canh|scene|clip|vid|video|c)[\s._-]*0*(\d+)(?:[\s._-].*)?$/) ||
    stem.match(/^0*(\d+)$/);
  if (m) {
    const num = Number(m[1]);
    const padded = `scene_${String(num).padStart(2, "0")}`;
    const byId = scenes.find((s) => s.id === padded);
    if (byId) return byId.id;
    if (num >= 1 && num <= scenes.length) return scenes[num - 1].id;
  }
  return null;
}

export function GoogleFlowPanel({
  detail,
  onNotify,
}: {
  detail: ProjectDetail;
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const slug = detail.slug;
  const scenes = detail.project.scenes;

  const heroScenes = useMemo(
    () => scenes.filter((s) => Boolean(s.animate || s.visual?.mode === "i2v")),
    [scenes]
  );

  const [filter, setFilter] = useState<FlowFilter>(heroScenes.length > 0 ? "hero" : "all");
  const [showTips, setShowTips] = useState(false);
  const [copiedMap, setCopiedMap] = useState<Record<string, boolean>>(() => loadCopiedMap(slug));
  const [dragOver, setDragOver] = useState(false);
  const [cardDragId, setCardDragId] = useState<string | null>(null);
  const [pendingClips, setPendingClips] = useState<PendingClipMap[]>([]);
  const [isMatching, setIsMatching] = useState(false);
  const [deletingSceneId, setDeletingSceneId] = useState<string | null>(null);
  const [clipBust, setClipBust] = useState<number>(() => Date.now());
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    setCopiedMap(loadCopiedMap(slug));
  }, [slug]);

  const visibleScenes = filter === "hero" && heroScenes.length > 0 ? heroScenes : scenes;
  const clipsCount = scenes.filter((s) => s.has_clip).length;
  const missingHeroCount = heroScenes.filter(s => !s.has_clip && s.has_image).length;
  const hasVisibleImages = visibleScenes.some((s) => s.has_image);

  const duplicateClipWarning = useMemo(() => {
    if (pendingClips.length < 2) return null;
    const seenTargets = new Set<string>();
    const dupTargets: string[] = [];
    const seenSizes = new Map<number, string>();
    const dupFiles: string[] = [];
    for (const item of pendingClips) {
      if (item.targetSceneId && seenTargets.has(item.targetSceneId)) {
        dupTargets.push(item.targetSceneId);
      }
      if (item.targetSceneId) seenTargets.add(item.targetSceneId);
      const prevName = seenSizes.get(item.file.size);
      if (prevName && item.file.size > 0) {
        dupFiles.push(`${prevName} & ${item.file.name}`);
      } else {
        seenSizes.set(item.file.size, item.file.name);
      }
    }
    if (dupFiles.length > 0) {
      return `Tệp có dung lượng giống hệt (${dupFiles[0]}). Kiểm tra lại kẻo gắn trùng cùng 1 clip.`;
    }
    if (dupTargets.length > 0) {
      const idx = scenes.findIndex((s) => s.id === dupTargets[0]) + 1;
      return `Nhiều clip đang cùng chọn Cảnh ${idx || dupTargets[0]}. Hãy đổi cảnh đích để tránh ghi đè.`;
    }
    return null;
  }, [pendingClips, scenes]);

  const markCopied = async (key: string, text: string, label: string) => {
    if (!text.trim()) {
      onNotify(`Cảnh này chưa có ${label.toLowerCase()}.`, "error");
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      const next = { ...copiedMap, [key]: true };
      setCopiedMap(next);
      saveCopiedMap(slug, next);
      onNotify(`Đã chép ${label}.`);
    } catch {
      onNotify("Trình duyệt không cho phép sao chép tự động.", "error");
    }
  };

  const handleStageFiles = async (rawFiles: File[]) => {
    const validExt = rawFiles.filter((f) => /\.(mp4|mov|webm)$/i.test(f.name));
    if (validExt.length === 0) {
      onNotify("Vui lòng chọn tệp video định dạng .mp4, .mov hoặc .webm.", "error");
      return;
    }
    if (validExt.length < rawFiles.length) {
      onNotify(`Đã bỏ qua ${rawFiles.length - validExt.length} tệp không phải video.`, "info");
    }

    // Immediate client-side guess (supports canh1, cảnh 2, scene_03, 01) while backend extracts first-frame thumbnails.
    const initial: PendingClipMap[] = validExt.map((file, idx) => {
      const byName = guessSceneId(file.name, scenes);
      const fallback = scenes[Math.min(idx, scenes.length - 1)]?.id || "scene_01";
      return {
        file,
        targetSceneId: byName || fallback,
        confidence: byName ? 100 : 0,
        method: byName ? "filename" : "pending",
        thumbnailUrl: "",
        reason: byName ? "Khớp tên file" : "Đang so khớp frame đầu...",
      };
    });
    setPendingClips(initial);

    setIsMatching(true);
    try {
      const res = await api.matchSceneClipsPreview(slug, validExt);
      setPendingClips((prev) => {
        if (prev.length !== validExt.length) return prev;
        return validExt.map((file, idx) => {
          const m = res.matches[idx];
          const matchedId = m?.scene_id || prev[idx]?.targetSceneId || scenes[0]?.id || "scene_01";
          return {
            file,
            targetSceneId: matchedId,
            confidence: m?.confidence ?? prev[idx]?.confidence ?? 0,
            method: m?.method ?? "unmatched",
            thumbnailUrl: m?.thumbnail_url || "",
            reason: m?.reason || "Hãy kiểm tra cảnh đích",
          };
        });
      });
    } catch {
      onNotify("Chưa so khớp tự động được frame đầu — bạn có thể chọn cảnh bằng tay bên dưới.", "info");
    } finally {
      setIsMatching(false);
    }
  };

  const uploadBatchMut = useMutation({
    mutationFn: () =>
      api.uploadSceneClipsBatch(
        slug,
        pendingClips.map((p) => p.file),
        pendingClips.map((p) => p.targetSceneId)
      ),
    onSuccess: (res) => {
      const uploadedNames = new Set(res.matched.map((m) => m.filename));
      setPendingClips((prev) =>
        res.skipped.length > 0 ? prev.filter((p) => !uploadedNames.has(p.file.name)) : []
      );
      setClipBust(Date.now());
      qc.invalidateQueries({ queryKey: ["project", slug] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      if (res.skipped.length > 0) {
        onNotify(
          `Đã lưu ${res.total_uploaded} clip (bỏ qua ${res.skipped.length} lỗi: ${res.skipped[0].reason}).`,
          res.total_uploaded > 0 ? "info" : "error"
        );
      } else {
        onNotify(`Đã lưu ${res.total_uploaded} clip. Tiếp tục sang Âm thanh & dựng để ghép video.`);
      }
    },
    onError: (err) => onNotify(`Chưa tải được clip: ${(err as Error).message}`, "error"),
  });

  const singleDropMut = useMutation({
    mutationFn: ({ sceneId, file }: { sceneId: string; file: File }) =>
      api.uploadSceneClip(slug, sceneId, file),
    onSuccess: (_res, vars) => {
      setClipBust(Date.now());
      const idx = scenes.findIndex((s) => s.id === vars.sceneId) + 1;
      qc.invalidateQueries({ queryKey: ["project", slug] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      onNotify(`Đã gắn clip trực tiếp vào Cảnh ${idx || vars.sceneId}.`);
    },
    onError: (err) => onNotify(`Chưa gắn được clip: ${(err as Error).message}`, "error"),
  });

  const deleteClipMut = useMutation({
    mutationFn: (sceneId: string) => api.deleteSceneClip(slug, sceneId),
    onMutate: (sceneId) => setDeletingSceneId(sceneId),
    onSuccess: (_res, sceneId) => {
      setClipBust(Date.now());
      qc.invalidateQueries({ queryKey: ["project", slug] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      onNotify(`Đã xóa clip của ${sceneId}. Cảnh sẽ tự dùng ảnh tĩnh + camera.`);
    },
    onError: (err) => onNotify(`Chưa xóa được clip: ${(err as Error).message}`, "error"),
    onSettled: () => setDeletingSceneId(null),
  });

  return (
    <div className="space-y-3">
      {/* Compact Single Toolbar + Slim Drop Bar */}
      <div className="rounded-2xl bg-white border border-[#E2E8F0] p-3.5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex p-0.5 rounded-xl bg-[#F8FAFC] border border-[#E2E8F0] gap-0.5">
              {heroScenes.length > 0 && (
                <button
                  type="button"
                  onClick={() => setFilter("hero")}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                    filter === "hero" ? "bg-white text-[#4F46E5] shadow-xs" : "text-[#64748B]"
                  }`}
                >
                  Ưu tiên ({heroScenes.length})
                </button>
              )}
              <button
                type="button"
                onClick={() => setFilter("all")}
                className={`px-2.5 py-1 rounded-lg text-xs font-semibold transition-colors ${
                  filter === "all" ? "bg-white text-[#4F46E5] shadow-xs" : "text-[#64748B]"
                }`}
              >
                Tất cả ({scenes.length})
              </button>
            </div>
            <span className="text-[13px] text-[var(--studio-muted)]">
              <strong className="text-[var(--studio-success)]">Tự tạo chuyển động mượt · Khuyên dùng</strong> · Đã gắn{" "}
              <strong className="text-[var(--studio-title)]">{clipsCount}/{scenes.length}</strong> clip AI
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {hasVisibleImages && (
              <a
                href={api.getFlowImagesZipUrl(slug, filter === "hero" && heroScenes.length > 0)}
                download={`${slug}_flow_images.zip`}
                className="studio-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12.5px] font-semibold"
                title="Tải gói ảnh các cảnh để tạo clip AI bên ngoài"
              >
                <Download className="w-3.5 h-3.5" strokeWidth={1.75} />
                Tải gói ảnh (.zip)
              </a>
            )}
            <a
              href={api.getFlowExportUrl(slug, filter === "hero" && heroScenes.length > 0)}
              download={`${slug}_flow.txt`}
              className="studio-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12.5px] font-semibold"
            >
              <Download className="w-3.5 h-3.5" strokeWidth={1.75} />
              Tải gợi ý (.txt)
            </a>
            <button
              type="button"
              onClick={() => setShowTips((v) => !v)}
              className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl border text-[12.5px] font-semibold transition-colors cursor-pointer ${
                showTips
                  ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                  : "bg-[var(--studio-surface-2)] border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}
            >
              <HelpCircle className="w-3.5 h-3.5" strokeWidth={1.75} />
              Mẹo 9:16
            </button>
          </div>
        </div>

        {showTips && (
          <div className="rounded-xl bg-[#EEF2FF]/75 border border-[#C7D2FE] px-3 py-2 text-[11.5px] text-[#312E81] space-y-1">
            <ol className="list-decimal list-inside space-y-0.5 leading-relaxed">
              <li>
                Trong Google Flow, chọn <strong>⚙️ Cài đặt → Dọc 9:16 (Portrait)</strong> trước khi tạo.
              </li>
              <li>
                Gửi ảnh (đã đặt sẵn tên <strong>canh1.png, canh2.png…</strong>) làm <strong>First Frame</strong> rồi dán mô tả Video.
              </li>
              <li>
                Khi tải clip về: đặt tên <strong>canh1.mp4</strong> hoặc kéo thẳng cả lô — tool tự khớp theo <strong>frame đầu ($0 AI)</strong>.
              </li>
            </ol>
          </div>
        )}

        {/* Slim Batch Drag & Drop Bar */}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            void handleStageFiles(Array.from(e.dataTransfer.files ?? []));
          }}
          className={`rounded-xl border border-dashed px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 transition-colors ${
            dragOver
              ? "border-[#4F46E5] bg-[#EEF2FF]"
              : "border-[#CBD5E1] bg-[#F8FAFC] hover:border-[#4F46E5]/60"
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".mp4,.mov,.webm,video/mp4,video/quicktime,video/webm"
            className="hidden"
            onChange={(e) => {
              const files = Array.from(e.target.files ?? []);
              if (files.length > 0) void handleStageFiles(files);
              e.target.value = "";
            }}
          />
          <div className="flex items-center gap-2 min-w-0 text-xs text-[#334155]">
            <UploadCloud className="w-4 h-4 text-[#4F46E5] shrink-0" strokeWidth={1.75} />
            <span className="truncate">
              <strong>Kéo thả nhiều clip .mp4</strong> (nhận tên <code>canh1</code>, <code>canh2</code>… hoặc tự khớp ảnh đầu)
            </span>
          </div>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-[#E2E8F0] hover:bg-[#EEF2FF] hover:text-[#4F46E5] text-xs font-semibold text-[#334155] shrink-0"
          >
            Chọn tệp video
          </button>
        </div>

        {/* Side-by-side Visual Match Preview */}
        {pendingClips.length > 0 && (
          <div className="rounded-xl border border-[#C7D2FE] bg-[#EEF2FF]/45 p-3 space-y-2.5">
            <div className="flex items-center justify-between gap-2">
              <div className="text-xs font-bold text-[#0F172A] flex items-center gap-2">
                <span>Xem trước ghép cảnh ({pendingClips.length} clip)</span>
                {isMatching && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-medium text-[#4F46E5]">
                    <Loader2 className="w-3 h-3 animate-spin" /> Đang so khớp frame đầu...
                  </span>
                )}
              </div>
              <button
                type="button"
                onClick={() => setPendingClips([])}
                className="p-1 rounded-lg text-[#64748B] hover:bg-white"
                aria-label="Hủy danh sách tạm"
              >
                <X className="w-3.5 h-3.5" strokeWidth={2} />
              </button>
            </div>

            {duplicateClipWarning && (
              <div className="rounded-lg bg-[#FEF3C7] border border-[#FDE68A] px-3 py-1.5 text-[11px] text-[#92400E] flex items-start gap-2">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5 text-[#B45309]" strokeWidth={2} />
                <span>{duplicateClipWarning}</span>
              </div>
            )}

            <div className="space-y-1.5">
              {pendingClips.map((item, idx) => {
                const targetScene = scenes.find((s) => s.id === item.targetSceneId);
                const badgeTone =
                  item.method === "filename" || item.confidence >= 80
                    ? "success"
                    : item.method === "pending"
                      ? "info"
                      : "warning";
                const badgeLabel =
                  item.method === "filename"
                    ? "Khớp tên file"
                    : item.method === "pending"
                      ? "Đang quét..."
                      : item.confidence >= 80
                        ? `Khớp ${item.confidence}%`
                        : item.confidence > 0
                          ? `Cần kiểm tra (${item.confidence}%)`
                          : "Chọn tay";

                return (
                  <div
                    key={`${item.file.name}-${idx}`}
                    className="rounded-lg bg-white border border-[#E2E8F0] px-2.5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0 flex-1">
                      <div className="w-8 h-14 rounded-md bg-[#0F172A] overflow-hidden shrink-0 flex items-center justify-center border border-[#E2E8F0]">
                        {item.thumbnailUrl ? (
                          <img src={item.thumbnailUrl} alt={item.file.name} className="w-full h-full object-cover" />
                        ) : (
                          <ImageIcon className="w-3.5 h-3.5 text-[#94A3B8]" />
                        )}
                      </div>
                      <ArrowRight className="w-3.5 h-3.5 text-[#94A3B8] shrink-0" />
                      <div className="w-8 h-14 rounded-md bg-[#F1F5F9] overflow-hidden shrink-0 flex items-center justify-center border border-[#E2E8F0]">
                        {targetScene?.image_url ? (
                          <img src={targetScene.image_url} alt={targetScene.id} className="w-full h-full object-cover" />
                        ) : (
                          <ImageIcon className="w-3.5 h-3.5 text-[#94A3B8]" />
                        )}
                      </div>
                      <div className="min-w-0">
                        <div className="font-medium text-[#0F172A] truncate max-w-[190px]" title={item.file.name}>
                          {item.file.name}
                        </div>
                        <div className="mt-0.5">
                          <StatusBadge tone={badgeTone} label={badgeLabel} />
                        </div>
                      </div>
                    </div>

                    <select
                      value={item.targetSceneId}
                      onChange={(e) =>
                        setPendingClips((prev) =>
                          prev.map((row, i) =>
                            i === idx
                              ? { ...row, targetSceneId: e.target.value, method: "filename", confidence: 100 }
                              : row
                          )
                        )
                      }
                      className="px-2.5 py-1.5 rounded-lg bg-[#F8FAFC] border border-[#E2E8F0] text-xs font-medium text-[#0F172A]"
                    >
                      {scenes.map((sc, sIdx) => (
                        <option key={sc.id} value={sc.id}>
                          Cảnh {sIdx + 1} ({sc.animate ? "Ưu tiên" : "Tĩnh"})
                        </option>
                      ))}
                    </select>
                  </div>
                );
              })}
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setPendingClips([])}
                className="px-3 py-1.5 rounded-xl bg-white border border-[#E2E8F0] text-xs font-semibold text-[#334155]"
              >
                Hủy
              </button>
              <LoadingButton
                size="sm"
                loading={uploadBatchMut.isPending}
                loadingText="Đang lưu..."
                icon={<UploadCloud className="w-3.5 h-3.5" strokeWidth={1.75} />}
                onClick={() => uploadBatchMut.mutate()}
              >
                Lưu {pendingClips.length} clip
              </LoadingButton>
            </div>
          </div>
        )}
      </div>

      {/* Per-scene Flow Cards (also support direct .mp4 drop per card) */}
      <div className="space-y-2.5">
        {visibleScenes.map((sc) => {
          const globalIdx = scenes.findIndex((x) => x.id === sc.id) + 1;
          const isHero = Boolean(sc.animate || sc.visual?.mode === "i2v");
          const vidKey = `${sc.id}:vid`;
          const vidCopied = Boolean(copiedMap[vidKey]);
          const imgPrompt = sc.image_prompt || "";
          const vidPrompt = formatFlowVideoPrompt(sc.video_prompt || sc.visual?.motion_prompt || "");
          const isDropHere = cardDragId === sc.id;

          return (
            <div
              key={sc.id}
              onDragOver={(e) => {
                e.preventDefault();
                setCardDragId(sc.id);
              }}
              onDragLeave={() => setCardDragId((cur) => (cur === sc.id ? null : cur))}
              onDrop={(e) => {
                e.preventDefault();
                setCardDragId(null);
                const f = Array.from(e.dataTransfer.files ?? []).find((x) =>
                  /\.(mp4|mov|webm)$/i.test(x.name)
                );
                if (f) singleDropMut.mutate({ sceneId: sc.id, file: f });
              }}
              className={`rounded-2xl bg-white border p-3.5 flex flex-col sm:flex-row gap-3.5 items-start transition-colors ${
                isDropHere ? "border-[#4F46E5] bg-[#EEF2FF]/40 ring-2 ring-[#C7D2FE]" : "border-[#E2E8F0]"
              }`}
            >
              <div className="w-20 sm:w-24 aspect-[9/16] rounded-xl bg-black border border-[#E2E8F0] overflow-hidden shrink-0 flex items-center justify-center relative">
                {sc.clip_url ? (
                  <video
                    key={`${sc.clip_url}-${clipBust}`}
                    src={`${sc.clip_url}${sc.clip_url.includes("?") ? "&" : "?"}v=${clipBust}`}
                    muted
                    controls
                    className="w-full h-full object-contain bg-black"
                  />
                ) : sc.image_url ? (
                  <img src={sc.image_url} alt={`Cảnh ${globalIdx}`} className="w-full h-full object-cover" />
                ) : (
                  <ImageIcon className="w-5 h-5 text-[#94A3B8]" strokeWidth={1.75} />
                )}
              </div>

              <div className="flex-1 min-w-0 space-y-2 w-full">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-[#0F172A]">Cảnh {globalIdx}</span>
                    {sc.has_clip ? (
                      <StatusBadge tone="success" label="Đã có clip" />
                    ) : isHero ? (
                      <StatusBadge tone="info" label="Ưu tiên" />
                    ) : (
                      <StatusBadge tone="neutral" label="Ảnh tĩnh" />
                    )}
                  </div>

                  {sc.has_clip && (
                    <LoadingButton
                      size="sm"
                      variant="ghost"
                      loading={deletingSceneId === sc.id}
                      loadingText="Đang xóa..."
                      icon={<Trash2 className="w-3.5 h-3.5" strokeWidth={1.75} />}
                      onClick={() => deleteClipMut.mutate(sc.id)}
                    >
                      Xóa clip
                    </LoadingButton>
                  )}
                </div>

                <p className="text-xs text-[#334155] leading-relaxed">
                  {sc.narration || "(Chưa có lời thoại)"}
                </p>

                <div className="flex flex-wrap items-center gap-2">
                  {sc.image_url && (
                    <a
                      href={sc.image_url}
                      download={`canh${globalIdx}.png`}
                      className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl border border-[#E2E8F0] bg-white hover:bg-[#F8FAFC] text-xs font-semibold text-[#334155] transition-colors"
                    >
                      <Download className="w-3.5 h-3.5" strokeWidth={1.75} />
                      Tải canh{globalIdx}.png
                    </a>
                  )}

                  <button
                    type="button"
                    onClick={() =>
                      markCopied(
                        vidKey,
                        formatFlowVideoPrompt(vidPrompt, sc),
                        `Prompt Google Flow Pro Cảnh ${globalIdx}`
                      )
                    }
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl border text-[12.5px] font-semibold transition-colors cursor-pointer ${
                      vidCopied
                        ? "bg-[var(--studio-success-soft)] border-[var(--studio-success)]/35 text-[var(--studio-success)]"
                        : "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] hover:brightness-110 text-[var(--studio-accent)]"
                    }`}
                  >
                    {vidCopied ? <Check className="w-3.5 h-3.5" strokeWidth={2.2} /> : <Copy className="w-3.5 h-3.5" strokeWidth={1.75} />}
                    {vidCopied ? "Đã chép Prompt Flow Pro" : "✨ Chép Prompt Flow Pro (5 tầng)"}
                  </button>

                  <span className="text-[11px] text-[#94A3B8]">
                    (kéo .mp4 thả vào thẻ để gắn nhanh)
                  </span>
                </div>

                <Accordion title="Xem trước mô tả & cắt clip">
                  <div className="space-y-2 pt-1 text-[11px] text-[#475569]">
                    <div>
                      <div className="font-bold text-[#0F172A] mb-0.5">Mô tả Ảnh (9:16):</div>
                      <div className="leading-relaxed">{imgPrompt || "(Chưa có)"}</div>
                    </div>
                    <div>
                      <div className="font-bold text-[#0F172A] mb-0.5">Mô tả Video (Google Flow):</div>
                      <div className="leading-relaxed">{vidPrompt || "(Chưa có)"}</div>
                    </div>
                    {sc.has_clip && (
                      <ClipTrimControls slug={slug} scene={sc} globalIdx={globalIdx} onNotify={onNotify} />
                    )}
                  </div>
                </Accordion>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function ClipTrimControls({
  slug,
  scene,
  globalIdx,
  onNotify,
}: {
  slug: string;
  scene: SceneItem;
  globalIdx: number;
  onNotify: (msg: string, tone?: ToastTone) => void;
}) {
  const qc = useQueryClient();
  const [trimStart, setTrimStart] = useState(String(scene.visual?.clip_trim_start ?? 0));
  const [trimEnd, setTrimEnd] = useState(
    scene.visual?.clip_trim_end ? String(scene.visual.clip_trim_end) : ""
  );

  const trimMut = useMutation({
    mutationFn: () =>
      api.patchScene(slug, scene.id, {
        clip_trim_start: Math.max(0, Number(trimStart) || 0),
        clip_trim_end: trimEnd.trim() ? Math.max(0, Number(trimEnd) || 0) : 0,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["project", slug] });
      onNotify(`Đã lưu đoạn cắt clip cho Cảnh ${globalIdx}. Bấm nút xuất MP4 ở cột phải để áp dụng.`);
    },
    onError: (err) => onNotify(`Chưa lưu được đoạn cắt: ${(err as Error).message}`, "error"),
  });

  return (
    <div className="pt-2 border-t border-[#E2E8F0] space-y-1.5">
      <div className="font-bold text-[#0F172A]">Cắt gọn đoạn đẹp nhất của clip Flow (tùy chọn):</div>
      <div className="flex flex-wrap items-center gap-2">
        <label className="flex items-center gap-1 text-[11px]">
          Từ (giây):
          <input
            type="number"
            min={0}
            step={0.1}
            value={trimStart}
            onChange={(e) => setTrimStart(e.target.value)}
            className="w-16 px-2 py-1 rounded-lg bg-white border border-[#E2E8F0]"
          />
        </label>
        <label className="flex items-center gap-1 text-[11px]">
          Đến (giây, trống = hết):
          <input
            type="number"
            min={0}
            step={0.1}
            value={trimEnd}
            onChange={(e) => setTrimEnd(e.target.value)}
            placeholder="hết"
            className="w-16 px-2 py-1 rounded-lg bg-white border border-[#E2E8F0]"
          />
        </label>
        <button
          type="button"
          onClick={() => trimMut.mutate()}
          disabled={trimMut.isPending}
          className="px-2.5 py-1 rounded-lg bg-[#4F46E5] text-white text-[11px] font-semibold disabled:opacity-50"
        >
          {trimMut.isPending ? "Đang lưu..." : "Lưu đoạn cắt"}
        </button>
      </div>
    </div>
  );
}
