import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, CheckCircle2, RefreshCw, Save, Sparkles } from "lucide-react";
import { api } from "../../api";
import { Accordion } from "../Accordion";
import { LoadingButton } from "../LoadingUI";
import { StatusBadge } from "../StatusBadge";
import type { ToastTone } from "../Toast";
import type { HookCandidate, LintPreviewResponse, ProjectDetail, SceneItem } from "../../types";
import {
  formatMotionLabel,
  formatPhaseLabel,
  formatSfxLabel,
  formatShotLabel,
  formatSkillLabel,
  newlinesToPipes,
  pipesToNewlines,
} from "../../lib/viLabels";
import { StickmanEditor, stickmanDraft, type StickmanDraft } from "./stickmanDraft";

const SHOT_TYPES = ["wide_world", "medium_scene", "close_reaction", "macro_object_only"];
const MOTIONS = ["zoom_in", "zoom_out", "slow_zoom_in", "punch_in", "pan_left", "pan_right", "shake", "static"];

interface SceneDraft {
  narration: string;
  subtitle_text: string;
  motion: string;
  sfx: string;
  actors: StickmanDraft;
  actorEdits?: boolean;
  resetHighlights?: boolean;
  source?: "image";
  shot_type: string;
}

function initDrafts(scenes: SceneItem[]): Record<string, SceneDraft> {
  const out: Record<string, SceneDraft> = {};
  for (const sc of scenes) {
    out[sc.id] = {
      narration: sc.narration || "",
      subtitle_text: sc.subtitle_text || "",
      motion: sc.motion || "zoom_in",
      sfx: sc.sfx || "none",
      actors: stickmanDraft(sc),
      shot_type: sc.shot_type || "medium_scene",
    };
  }
  return out;
}

export function ContentAnalysisPanel({
  detail,
  onNotify,
  onProceedImages,
  isBusy,
}: {
  detail: ProjectDetail;
  onNotify: (msg: string, tone?: ToastTone) => void;
  onProceedImages: () => void;
  isBusy?: boolean;
}) {
  const qc = useQueryClient();
  const slug = detail.slug;
  const scenes = detail.project.scenes || [];
  const [params] = useSearchParams();
  const target = params.get("scene");
  const reports = useQuery({ queryKey: ["retention-list"], queryFn: api.listRetention });
  const reportId = params.get("retention") || reports.data?.find((r) => r.project_slug === slug)?.id;
  const retention = useQuery({
    queryKey: ["retention", reportId],
    queryFn: () => api.getRetention(reportId!),
    enabled: !!reportId,
  });
  const report = retention.data?.project_slug === slug ? retention.data : null;

  useEffect(() => {
    if (target && report) {
      document.getElementById("script-" + target)?.scrollIntoView({ block: "center" });
    }
  }, [target, report]);

  const durationSec = Number(detail.project.meta?.targetDurationSec || detail.project.meta?.durationSec || 45);
  const [hookText, setHookText] = useState(scenes[0]?.narration || "");
  const [titleText, setTitleText] = useState(detail.project.meta?.title || slug);
  const [drafts, setDrafts] = useState<Record<string, SceneDraft>>(() => initDrafts(scenes));
  const [dirtyIds, setDirtyIds] = useState<Set<string>>(new Set());
  const [lint, setLint] = useState<LintPreviewResponse | null>(null);
  const [candidates, setCandidates] = useState<HookCandidate[]>(detail.hook_candidates || []);
  const [previews, setPreviews] = useState<Record<string, string>>({});

  const preview = useMutation({
    mutationFn: (hook: string) => api.previewHook(slug, hook),
    onSuccess: ({ preview_url }, hook) => {
      setPreviews((prev) => ({ ...prev, [hook]: preview_url + "?v=" + Date.now() }));
    },
    onError: (err) => onNotify((err as Error).message, "error"),
  });

  useEffect(() => {
    setHookText(detail.project.scenes?.[0]?.narration || "");
    setTitleText(detail.project.meta?.title || detail.slug);
    setDrafts(initDrafts(detail.project.scenes || []));
    setDirtyIds(new Set());
  }, [detail.slug, detail.project.scenes?.length]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    setCandidates(detail.hook_candidates || []);
    setPreviews({});
  }, [detail.slug, detail.hook_candidates]);

  const sfxQ = useQuery({
    queryKey: ["sfx-catalog"],
    queryFn: api.listSfxCatalog,
    staleTime: 5 * 60_000,
  });

  const totalWords = useMemo(() => {
    return scenes.reduce((sum, sc) => {
      const nar = sc.id === scenes[0]?.id ? hookText : drafts[sc.id]?.narration ?? sc.narration ?? "";
      return sum + nar.trim().split(/\s+/).filter(Boolean).length;
    }, 0);
  }, [scenes, drafts, hookText]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api
        .lintProjectPreview(slug, {
          hook_text: hookText,
          title: titleText,
          first_line: hookText,
          total_words: totalWords,
          duration_sec: durationSec,
        })
        .then(setLint)
        .catch(() => undefined);
    }, 350);
    return () => window.clearTimeout(t);
  }, [slug, hookText, titleText, totalWords, durationSec]);

  const updateDraft = (id: string, patch: Partial<SceneDraft>) => {
    setDrafts((prev) => ({ ...prev, [id]: { ...prev[id], ...patch } }));
    setDirtyIds((prev) => new Set(prev).add(id));
  };

  const [confirmCaption, setConfirmCaption] = useState(false);
  const editHook = (text: string) => {
    const first = scenes[0];
    if (!first) return;
    const draft = drafts[first.id];
    const plain = (value: string) => value.replace(/\|/g, " ").replace(/\s+/g, " ").trim();
    const linked = plain(draft.subtitle_text) === plain(hookText);
    setHookText(text);
    setConfirmCaption(!linked && !!draft.subtitle_text.trim() && text.trim() !== first.narration?.trim());
    updateDraft(first.id, { narration: text, ...(linked ? { subtitle_text: text } : {}) });
  };

  const applyCandidate = (c: HookCandidate) => {
    const first = scenes[0];
    if (!first) {
      setHookText(c.hook);
      return;
    }
    if (c.subtitle_text && c.subtitle_text.trim()) {
      setHookText(c.hook);
      setConfirmCaption(false);
      updateDraft(first.id, {
        narration: c.hook,
        subtitle_text: c.subtitle_text.trim(),
        resetHighlights: true,
      });
    } else {
      editHook(c.hook);
    }
  };

  const regenHooksMut = useMutation({
    mutationFn: () => api.regenerateHooks(slug),
    onSuccess: (res) => {
      const next = res.hook_candidates || [];
      setCandidates(next);
      if (next[0]) applyCandidate(next[0]);
      qc.invalidateQueries({ queryKey: ["project", slug] });
      onNotify(`Đã tạo ${next.length} câu mở đầu mới. Bấm Lưu nếu ưng ý.`);
    },
    onError: (err) => onNotify(`Chưa viết lại được câu mở đầu: ${(err as Error).message}`, "error"),
  });

  const saveAllChanges = async () => {
    await api.updateProjectReviewState(slug, {
      selected_hook: hookText.trim() || undefined,
      title: titleText.trim() || undefined,
    });
    for (const sid of dirtyIds) {
      const d = drafts[sid];
      if (!d) continue;
      const nar = sid === scenes[0]?.id ? hookText : d.narration;
      await api.patchScene(slug, sid, {
        shot_type: d.shot_type,
        narration: nar,
        subtitle_text: d.subtitle_text,
        ...(d.resetHighlights ? { highlight_words: [nar.trim().split(/\s+/).slice(-3).join(" ")] } : {}),
        motion: d.motion,
        sfx: d.sfx,
        ...(d.actorEdits ? d.actors : {}),
        ...(d.source ? { "visual.source": d.source } : {}),
        lang: "vi",
      });
    }
    setDirtyIds(new Set());
    setDrafts((prev) =>
      Object.fromEntries(
        Object.entries(prev).map(([id, draft]) => [
          id,
          { ...draft, actorEdits: false, resetHighlights: false, source: undefined },
        ])
      )
    );
    await qc.invalidateQueries({ queryKey: ["project", slug] });
  };

  const saveMut = useMutation({
    mutationFn: saveAllChanges,
    onSuccess: () => onNotify("Đã lưu thay đổi kịch bản."),
    onError: (err) => onNotify(`Chưa lưu được: ${(err as Error).message}`, "error"),
  });

  const proceedImagesMut = useMutation({
    mutationFn: async () => {
      await saveAllChanges();
      const next = await api.updateProjectReviewState(slug, { review_status: "script_approved" });
      qc.setQueryData(["project", slug], next);
      onProceedImages();
    },
    onError: (err) => onNotify(`Chưa chuyển bước được: ${(err as Error).message}`, "error"),
  });

  const ca = detail.content_analysis;
  const activeSkillKey = String(detail.project.director_skill || "").trim();
  const hs = lint?.hook_lint || detail.project.generation_meta?.hook_score;
  const hookTone = !hs ? "neutral" : hs.score >= 75 || hs.passed ? "success" : hs.score >= 50 ? "warning" : "danger";
  const tl = lint?.title_lint;
  const wb = lint?.word_budget;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Left Column: Hook + Clean Scene List */}
      <div className="lg:col-span-8 space-y-5">
        {/* Hook Card */}
        <section className="studio-card p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">Câu mở đầu (3 giây đầu)</h2>
              <p className="text-[13px] text-[var(--studio-muted)] mt-0.5">
                Câu mở đầu rõ ý, gây tò mò giúp giữ chân người xem ngay từ giây đầu tiên
              </p>
            </div>
            <div className="flex items-center gap-2">
              {hs && (
                <StatusBadge
                  tone={hookTone}
                  label={hs.score >= 75 || hs.passed ? "Mở đầu: Rất cuốn" : "Nên chỉnh mở đầu"}
                />
              )}
              <LoadingButton
                size="sm"
                variant="secondary"
                loading={regenHooksMut.isPending}
                loadingText="Đang gợi ý..."
                icon={<RefreshCw className="w-3.5 h-3.5" />}
                onClick={() => regenHooksMut.mutate()}
              >
                Thử câu khác
              </LoadingButton>
            </div>
          </div>

          <input
            value={hookText}
            onChange={(e) => editHook(e.target.value)}
            placeholder="Nhập câu mở đầu hấp dẫn..."
            className="studio-input w-full px-3.5 py-2.5 text-[15px]"
          />

          {confirmCaption && scenes[0] && (
            <div className="rounded-xl bg-[var(--studio-warning-soft)] border border-[var(--studio-warning)]/30 p-3 text-[13px] text-[var(--studio-warning)] flex flex-wrap items-center justify-between gap-2">
              <span>Bạn vừa sửa lời mở đầu. Có muốn cập nhật luôn chữ hiển thị của Cảnh 1 không?</span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => {
                    setConfirmCaption(false);
                    updateDraft(scenes[0].id, { subtitle_text: hookText, resetHighlights: true });
                  }}
                  className="px-3 py-1 rounded-lg bg-[var(--studio-accent)] text-white text-[12.5px] font-semibold cursor-pointer"
                >
                  Cập nhật chữ
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmCaption(false)}
                  className="studio-btn-secondary px-3 py-1 rounded-lg text-[12.5px] font-semibold cursor-pointer"
                >
                  Giữ chữ cũ
                </button>
              </div>
            </div>
          )}

          {candidates.length > 0 && (
            <div className="space-y-2">
              <div className="text-[12.5px] font-medium text-[var(--studio-muted)]">Gợi ý nhanh:</div>
              <div className="grid grid-cols-1 gap-2">
                {candidates.slice(0, 3).map((c, idx) => {
                  const chosen = c.hook.trim() === hookText.trim();
                  return (
                    <div
                      key={idx}
                      className={`rounded-xl border p-3 flex flex-wrap items-center justify-between gap-2 transition-colors ${
                        chosen
                          ? "border-[var(--studio-accent)] bg-[var(--studio-accent-soft)]"
                          : "border-[var(--studio-border)] bg-[var(--studio-surface-2)]/60 hover:border-[var(--studio-border-strong)]"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => applyCandidate(c)}
                        className="flex-1 text-left text-[13.5px] text-[var(--studio-title)] cursor-pointer"
                      >
                        {c.hook}
                      </button>
                      <div className="flex items-center gap-2 shrink-0">
                        <button
                          type="button"
                          onClick={() => preview.mutate(c.hook)}
                          disabled={preview.isPending}
                          className="studio-btn-secondary px-2.5 py-1 rounded-lg text-[12px] font-medium cursor-pointer"
                        >
                          Nghe thử
                        </button>
                        {chosen && <CheckCircle2 className="w-4 h-4 text-[var(--studio-accent)]" />}
                      </div>
                      {previews[c.hook] && (
                        <video src={previews[c.hook]} controls className="w-full max-w-[200px] rounded-lg mt-2" />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </section>

        {/* Scene Cards */}
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-[16px] font-semibold text-[var(--studio-title)]">
              Nội dung từng cảnh ({scenes.length} cảnh)
            </h2>
            {dirtyIds.size > 0 && (
              <span className="text-[12.5px] text-[var(--studio-warning)] font-medium">
                Có {dirtyIds.size} cảnh chưa lưu
              </span>
            )}
          </div>

          {scenes.map((sc, idx) => {
            const d = drafts[sc.id] || initDrafts([sc])[sc.id];
            const canEditActors =
              detail.project.render_mode !== "integrated_ai" &&
              (detail.project.composite_mode === "stickman_2d_over_3d_bg" ||
                detail.project.style_ref === "stickman_2d_on_3d" ||
                sc.scene_style === "stickman_2d_on_3d" ||
                Boolean(sc.stickman_overlay?.length));
            const phaseLabel = formatPhaseLabel(sc.phase, sc.beat);
            const feedback = report?.scene_breakdown.find((scene) => scene.scene_id === sc.id);

            return (
              <div
                key={sc.id}
                id={"script-" + sc.id}
                className={`studio-card p-4 sm:p-5 space-y-3.5 transition-colors ${
                  target === sc.id ? "border-[var(--studio-accent)]" : ""
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="px-2.5 py-0.5 rounded-lg bg-[var(--studio-surface-2)] border border-[var(--studio-border)] text-[12.5px] font-semibold text-[var(--studio-title)]">
                      Cảnh {idx + 1} · {phaseLabel}
                    </span>
                    {sc.bgm_mode === "comedy_silence" && (
                      <StatusBadge tone="warning" label="Ngắt nhạc tạo bất ngờ" />
                    )}
                    {sc.counter_badge && <StatusBadge tone="info" label="Có bộ đếm số liệu" />}
                  </div>
                  <span className="text-[12px] text-[var(--studio-muted)]">
                    Nhấn Enter để xuống dòng chữ đẹp hơn
                  </span>
                </div>

                {feedback && (
                  <div className="rounded-xl bg-[var(--studio-accent-soft)] border border-[var(--studio-accent-border)] p-3 text-[13px] text-[var(--studio-title)]">
                    <strong>
                      {report?.priority_scene_id === sc.id ? "Ưu tiên chỉnh · " : ""}
                      Giữ chân: {feedback.retention_start}% → {feedback.retention_end}%
                    </strong>
                    <p className="text-[var(--studio-muted)] mt-0.5">{feedback.suggestion}</p>
                  </div>
                )}

                {/* Unified clean Voiceover & On-screen Caption */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[13px] font-medium text-[var(--studio-muted)] mb-1.5">
                      Lời đọc
                    </label>
                    <textarea
                      rows={3}
                      value={idx === 0 ? hookText : d.narration}
                      onChange={(e) => {
                        if (idx === 0) editHook(e.target.value);
                        else updateDraft(sc.id, { narration: e.target.value });
                      }}
                      className="studio-input w-full px-3.5 py-2.5 text-[14.5px] leading-relaxed"
                    />
                  </div>
                  <div>
                    <label className="block text-[13px] font-medium text-[var(--studio-muted)] mb-1.5">
                      Chữ hiện trên màn hình
                    </label>
                    <textarea
                      rows={3}
                      value={pipesToNewlines(d.subtitle_text)}
                      onChange={(e) => {
                        if (idx === 0) setConfirmCaption(false);
                        updateDraft(sc.id, {
                          subtitle_text: newlinesToPipes(e.target.value),
                          resetHighlights: false,
                        });
                      }}
                      placeholder="Nhập chữ phụ đề, nhấn Enter để chia dòng..."
                      className="studio-input w-full px-3.5 py-2.5 text-[14.5px] leading-relaxed"
                    />
                  </div>
                </div>

                {/* Visible character/expression editor */}
                {canEditActors && (
                  <StickmanEditor
                    slug={slug}
                    scene={sc}
                    cast={detail.project.stickman_cast ?? []}
                    motion={d.motion}
                    voices={detail.voice_presets?.vi ?? []}
                    draft={d.actors}
                    onChange={(actors) => updateDraft(sc.id, { actors, actorEdits: true })}
                    narration={idx === 0 ? hookText : d.narration}
                    subtitle={d.subtitle_text}
                    shot={d.shot_type}
                  />
                )}

                {/* Collapsed Advanced Scene Details */}
                <Accordion title="Tùy chỉnh chi tiết cảnh">
                  <div className="space-y-3 pt-1">
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <div>
                        <label className="block text-[12.5px] font-medium text-[var(--studio-muted)] mb-1">
                          Chuyển động máy quay
                        </label>
                        <select
                          value={d.motion}
                          onChange={(e) => updateDraft(sc.id, { motion: e.target.value })}
                          className="studio-input w-full px-3 py-2 text-[13px]"
                        >
                          {MOTIONS.map((m) => (
                            <option key={m} value={m}>
                              {formatMotionLabel(m)}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-[12.5px] font-medium text-[var(--studio-muted)] mb-1">
                          Âm thanh điểm nhấn
                        </label>
                        <select
                          value={d.sfx}
                          onChange={(e) => updateDraft(sc.id, { sfx: e.target.value })}
                          className="studio-input w-full px-3 py-2 text-[13px]"
                        >
                          <option value="none">Không dùng</option>
                          {(sfxQ.data?.cues ?? []).map((cue) => (
                            <option key={cue.id} value={cue.id}>
                              {formatSfxLabel(cue.id, cue.label_vi)}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-[12.5px] font-medium text-[var(--studio-muted)] mb-1">
                          Góc khung hình
                        </label>
                        <select
                          value={d.shot_type}
                          onChange={(e) => updateDraft(sc.id, { shot_type: e.target.value })}
                          className="studio-input w-full px-3 py-2 text-[13px]"
                        >
                          {SHOT_TYPES.map((st) => (
                            <option key={st} value={st}>
                              {formatShotLabel(st)}
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>

                    {sc.image_prompt && (
                      <div className="text-[12.5px] text-[var(--studio-muted)] leading-relaxed">
                        <strong className="text-[var(--studio-text)]">Mô tả bối cảnh:</strong> {sc.image_prompt}
                      </div>
                    )}
                  </div>
                </Accordion>
              </div>
            );
          })}
        </section>
      </div>

      {/* Right Sticky Summary Column + 1 Vibrant Orange CTA */}
      <aside className="lg:col-span-4 lg:sticky lg:top-36 space-y-4">
        <div className="studio-card p-5 space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-[16px] font-semibold text-[var(--studio-title)] flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[var(--studio-accent)]" />
              Tóm tắt kịch bản
            </h2>
            {activeSkillKey && <StatusBadge tone="info" label={formatSkillLabel(activeSkillKey)} />}
          </div>

          <div>
            <label className="block text-[13px] font-medium text-[var(--studio-muted)] mb-1.5">
              Tiêu đề dự kiến
            </label>
            <input
              value={titleText}
              onChange={(e) => setTitleText(e.target.value)}
              className="studio-input w-full px-3 py-2 text-[14px]"
            />
            {tl && (
              <div className="text-[12px] text-[var(--studio-muted)] mt-1">
                Độ dài: {tl.main_len}/60 ký tự {tl.passed ? "· Dễ đọc trên điện thoại" : "· Nên rút gọn nhẹ"}
              </div>
            )}
          </div>

          <div className="grid grid-cols-2 gap-2.5 text-[13px]">
            <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-3">
              <div className="text-[var(--studio-muted)] text-[12px]">Số cảnh</div>
              <div className="font-bold text-[16px] text-[var(--studio-title)] mt-0.5">{scenes.length} cảnh</div>
            </div>
            <div className="rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] p-3">
              <div className="text-[var(--studio-muted)] text-[12px]">Độ dài lời thoại</div>
              <div className="font-bold text-[16px] text-[var(--studio-title)] mt-0.5">
                {wb ? `${wb.total_words} từ` : `${totalWords} từ`}
              </div>
            </div>
          </div>

          {(ca?.core_angle || ca?.twist_point) && (
            <div className="space-y-2.5 text-[13px] pt-1 border-t border-[var(--studio-border)]">
              {ca?.core_angle && (
                <div>
                  <div className="text-[12px] font-semibold text-[var(--studio-accent)]">Góc kể chính</div>
                  <p className="text-[var(--studio-text)] mt-0.5 leading-relaxed">{ca.core_angle}</p>
                </div>
              )}
              {ca?.twist_point && (
                <div>
                  <div className="text-[12px] font-semibold text-[var(--studio-warning)]">Điểm bất ngờ</div>
                  <p className="text-[var(--studio-text)] mt-0.5 leading-relaxed">{ca.twist_point}</p>
                </div>
              )}
            </div>
          )}

          <div className="space-y-2.5 pt-2 border-t border-[var(--studio-border)]">
            <LoadingButton
              disabled={confirmCaption || saveMut.isPending || !scenes.length || !hookText.trim()}
              loading={proceedImagesMut.isPending || isBusy}
              loadingText="Đang chuyển bước..."
              className="w-full py-3"
              onClick={() => proceedImagesMut.mutate()}
            >
              <span className="inline-flex items-center gap-1.5">
                Duyệt kịch bản → Tạo hình ảnh
                <ArrowRight className="w-4 h-4" />
              </span>
            </LoadingButton>

            <LoadingButton
              size="sm"
              variant="secondary"
              disabled={confirmCaption}
              loading={saveMut.isPending}
              loadingText="Đang lưu..."
              icon={<Save className="w-3.5 h-3.5" />}
              className="w-full"
              onClick={() => saveMut.mutate()}
            >
              Lưu nháp kịch bản
            </LoadingButton>
          </div>
        </div>
      </aside>
    </div>
  );
}
