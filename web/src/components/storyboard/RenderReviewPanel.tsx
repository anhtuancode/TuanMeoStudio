import { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  Download,
  PencilLine,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { api } from "../../api";
import { LoadingButton } from "../LoadingUI";
import { StatusBadge } from "../StatusBadge";
import type { ToastTone } from "../Toast";
import type { LintPreviewResponse, ProjectDetail } from "../../types";
import { formatQaIssueVi } from "../../lib/viLabels";

export function RenderReviewPanel({
  detail,
  videoUrl,
  renderBust,
  onNotify,
  onGoBackEdit,
  onQuickRerender,
  onApproveAndPublish,
  canApprove,
  onCheckQa,
  isRendering,
}: {
  detail: ProjectDetail;
  videoUrl: string | null;
  renderBust: number;
  onNotify: (msg: string, tone?: ToastTone) => void;
  onGoBackEdit: () => void;
  onQuickRerender: () => void;
  onApproveAndPublish: () => void;
  canApprove: boolean;
  onCheckQa: () => void;
  isRendering?: boolean;
}) {
  const qc = useQueryClient();
  const slug = detail.slug;
  const qa = detail.qa_report;
  const player = useRef<HTMLVideoElement>(null);
  const [showPreview, setShowPreview] = useState(false);
  const seo = detail.seo;
  const firstNar = detail.project.scenes?.[0]?.narration || "";

  const [title, setTitle] = useState(detail.project.meta?.title || seo?.selected_title || slug);
  const [description, setDescription] = useState(
    seo?.description || detail.localizations?.vi?.metadata?.description || ""
  );
  const [firstComment, setFirstComment] = useState(detail.first_comment_text ?? seo?.pinned_comment ?? "");
  const [acceptWarning, setAcceptWarning] = useState(false);
  const [lint, setLint] = useState<LintPreviewResponse | null>(null);
  const [qaOpen, setQaOpen] = useState(false);
  const [autoSaveState, setAutoSaveState] = useState<"idle" | "saving" | "saved">("saved");
  const hydratedRef = useRef(false);

  useEffect(() => {
    hydratedRef.current = false;
    setTitle(detail.project.meta?.title || detail.seo?.selected_title || detail.slug);
    setDescription(detail.seo?.description || detail.localizations?.vi?.metadata?.description || "");
    setFirstComment(detail.first_comment_text ?? detail.seo?.pinned_comment ?? "");
    setAutoSaveState("saved");
    const t = window.setTimeout(() => {
      hydratedRef.current = true;
    }, 50);
    return () => window.clearTimeout(t);
  }, [
    detail.slug,
    detail.project.meta?.title,
    detail.seo?.selected_title,
    detail.seo?.description,
    detail.seo?.pinned_comment,
    detail.localizations?.vi?.metadata?.description,
    detail.first_comment_text,
  ]);

  useEffect(() => {
    const t = window.setTimeout(() => {
      api
        .lintProjectPreview(slug, { title, first_line: firstNar })
        .then(setLint)
        .catch(() => undefined);
    }, 350);
    return () => window.clearTimeout(t);
  }, [slug, title, firstNar]);

  // Debounced auto-save for Title / Description / Pinned Comment
  useEffect(() => {
    if (!hydratedRef.current) return;
    setAutoSaveState("saving");
    const timer = window.setTimeout(() => {
      api
        .updateProjectReviewState(slug, {
          title: title.trim() || undefined,
          description: description.trim(),
          first_comment_text: firstComment.trim(),
        })
        .then(() => {
          setAutoSaveState("saved");
          qc.invalidateQueries({ queryKey: ["project", slug] });
        })
        .catch(() => setAutoSaveState("idle"));
    }, 800);
    return () => window.clearTimeout(timer);
  }, [slug, title, description, firstComment, qc]);

  const genSeoMut = useMutation({
    mutationFn: () => api.generateProjectSeoNow(slug),
    onSuccess: (next) => {
      qc.setQueryData(["project", slug], next);
      const nextDesc = next.seo?.description || next.localizations?.vi?.metadata?.description || "";
      const nextComment = next.first_comment_text ?? next.seo?.pinned_comment ?? "";
      setDescription(nextDesc);
      setFirstComment(nextComment);
      if (!title.trim() && (next.project.meta?.title || next.seo?.selected_title)) {
        setTitle(next.project.meta?.title || next.seo?.selected_title || slug);
      }
      onNotify("Đã viết lại tiêu đề, mô tả và bình luận ghim!");
    },
    onError: (err) => onNotify(`Chưa viết lại được nội dung: ${(err as Error).message}`, "error"),
  });

  const approveMut = useMutation({
    mutationFn: () =>
      api.updateProjectReviewState(slug, {
        review_status: "approved",
        video_sha256: qa?.video_sha256 ?? "",
        accept_warning: acceptWarning,
        title: title.trim() || undefined,
        description: description.trim(),
        first_comment_text: firstComment.trim(),
      }),
    onSuccess: (next) => {
      qc.setQueryData(["project", slug], next);
      onNotify("Đã duyệt video. Chọn kênh và giờ đăng trên YouTube.");
      qc.invalidateQueries({ queryKey: ["project", slug] });
      onApproveAndPublish();
    },
    onError: (err) => onNotify(`Chưa duyệt được video: ${(err as Error).message}`, "error"),
  });

  useEffect(() => setAcceptWarning(false), [qa?.video_sha256, slug]);
  const srcWithBust = videoUrl
    ? `${videoUrl}${videoUrl.includes("?") ? "&" : "?"}v=${renderBust || detail.lang_status?.vi?.mtime || 0}`
    : null;
  const tl = lint?.title_lint;
  const preview = !isRendering && detail.commercial_preview_url;
  const playerUrl = showPreview && preview ? preview : srcWithBust;
  const issueCount = qa?.issues?.length ?? 0;
  const az = qa?.az_review;
  const qaPassed = qa?.status === "passed" && (!az || az.passed);
  const qaFailed = qa?.status === "failed";
  const isThreads = detail.project.engine === "threads_gameplay";

  return (
    <div className="space-y-4">
      {/* Compact Quality Check Bar right above player */}
      <div
        className={`rounded-2xl border px-4 py-3 transition-colors ${
          qaPassed
            ? "bg-[var(--studio-success-soft)] border-[var(--studio-success)]/30"
            : qaFailed
              ? "bg-[var(--studio-danger-soft)] border-[var(--studio-danger)]/35"
              : "bg-[var(--studio-warning-soft)] border-[var(--studio-warning)]/35"
        }`}
      >
        <button
          type="button"
          onClick={() => setQaOpen((v) => !v)}
          className="w-full flex flex-wrap items-center justify-between gap-2 text-left cursor-pointer"
        >
          <span
            className={`inline-flex items-center gap-2 text-[13.5px] font-semibold ${
              qaPassed
                ? "text-[var(--studio-success)]"
                : qaFailed
                  ? "text-[var(--studio-danger)]"
                  : "text-[var(--studio-warning)]"
            }`}
          >
            {qaPassed ? (
              <CheckCircle2 className="w-4 h-4 shrink-0" strokeWidth={2.2} />
            ) : (
              <AlertTriangle className="w-4 h-4 shrink-0" strokeWidth={2.2} />
            )}
            <span>
              {detail.needs_rerender ? "Cần dựng lại" : az?.ai.status === "review" ? "AI yêu cầu xem lại" : az && !az.passed ? "Chờ kiểm duyệt AI" : qaPassed ? "QA kỹ thuật đạt" : `${issueCount} lưu ý cần xem`}
              {qa?.creative && !detail.needs_rerender && ` · Điểm tự động ${qa.creative.score}/100`}
            </span>
          </span>
          <span className="inline-flex items-center gap-1 text-[12.5px] font-medium text-[var(--studio-muted)]">
            <span>{qaOpen ? "Thu gọn" : "Chi tiết"}</span>
            <ChevronDown className={`w-4 h-4 transition-transform ${qaOpen ? "rotate-180" : ""}`} />
          </span>
        </button>

        {qaOpen && (
          <div className="mt-3 pt-3 border-t border-white/10 space-y-2.5 text-[13px]">
            {detail.needs_rerender && (
              <div className="text-[var(--studio-warning)] font-medium">
                Video vừa có chỉnh sửa mới — hãy bấm “Dựng lại nhanh” trước khi duyệt.
              </div>
            )}
            {issueCount > 0 ? (
              <ul className="list-disc list-inside space-y-1 text-[var(--studio-text)]">
                {qa!.issues.map((iss, i) => (
                  <li key={i}>{formatQaIssueVi(iss, detail.project.scenes)}</li>
                ))}
              </ul>
            ) : (
              <div className="text-[var(--studio-text)]">
                {detail.needs_rerender ? "Báo cáo thuộc bản dựng trước." : "Không phát hiện lỗi kỹ thuật."}
              </div>
            )}
            {qa && !detail.needs_rerender && <p>
              {qa.content_check === "compared" ? "Đã đối chiếu mẫu hình và tiếng với bản dựng." :
                qa.content_check === "samples_only" ? "Chỉ kiểm tra mẫu từ MP4." : "Chưa xác minh nội dung."}
              {" "}Cần xem diễn xuất và nội dung trước khi duyệt.
            </p>}
            {az && !detail.needs_rerender && <section className="space-y-2">
              <p>{az.ai.reason || `AI · ${az.ai.score}/10`}</p>
              {az.sheet && <a className="underline" target="_blank" rel="noreferrer"
                href={`/api/projects/${encodeURIComponent(slug)}/media/.build_tmp/vi/${az.sheet}?v=${renderBust}`}>Xem ảnh kiểm tra MP4</a>}
              {az.scenes.map(row => {
                const result = az.ai.scenes?.find(s => s.id === row.id);
                const issues = [...row.errors, ...(result?.defects ?? [])];
                return <p key={row.id}>
                  {row.id} · {row.times.join(" / ")}s
                  {result && ` · ${result.score}/10${result.critical ? " · Lỗi nghiêm trọng" : ""}`}
                  {issues.length > 0 && ` · ${issues.join(" · ")}`}
                </p>;
              })}
            </section>}
            {qa?.creative && !detail.needs_rerender && (
              <div className="space-y-2">
                <p>Điểm thấp nhất {qa.release_gate?.weakest_scene_score ?? "—"}/100 · Mức phát hành 85 tổng, 75 mỗi {isThreads ? "thẻ" : "cảnh"}.</p>
                {qa.creative.scenes.map((scene, i) => (
                  <div key={scene.scene_id} className="border-t border-[var(--studio-border)] pt-2">
                    <div className="flex flex-wrap justify-between gap-2">
                      <span>{isThreads ? "Thẻ" : "Cảnh"} {i + 1} · {scene.start_sec}–{scene.end_sec}s · {scene.score}/100</span>
                      {isThreads && <a className="text-[var(--studio-accent)]"
                        href={`/threads?project=${encodeURIComponent(slug)}&card=${scene.scene_id}`}>Sửa thẻ</a>}
                    </div>
                    {scene.issues.map((issue, n) => <p key={n} className="text-[var(--studio-warning)]">{issue.message} {issue.suggestion}</p>)}
                  </div>
                ))}
              </div>
            )}
            {videoUrl && !detail.needs_rerender && (
              <LoadingButton size="sm" variant="secondary" disabled={isRendering} onClick={onCheckQa}>
                Kiểm tra lại chất lượng
              </LoadingButton>
            )}
          </div>
        )}
      </div>

      {/* 2-Column Main Layout: True 9:16 Player (left) + YouTube Publishing Details (right) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left Column: True 9:16 Player + Quick Action Bar */}
        <div className="lg:col-span-5 studio-card p-5 space-y-4">
          {preview && (
            <div className="flex items-center justify-center gap-2">
              <button className="studio-btn-secondary aria-pressed:!bg-[var(--studio-accent)] aria-pressed:!text-white px-3 py-2 text-xs rounded-lg" aria-pressed={!showPreview}
                onClick={() => setShowPreview(false)}>Bản duyệt</button>
              <button className="studio-btn-secondary aria-pressed:!bg-[var(--studio-accent)] aria-pressed:!text-white px-3 py-2 text-xs rounded-lg" aria-pressed={showPreview}
                onClick={() => setShowPreview(true)}>Thử 2D-on-3D</button>
            </div>
          )}
          {showPreview && preview && <p className="text-center text-xs text-[var(--studio-muted)]">
            Điểm QA, nút duyệt và tải MP4 áp dụng cho bản duyệt.
          </p>}
          {playerUrl ? (
            <div className="mx-auto w-full max-w-[300px] aspect-[9/16] rounded-2xl overflow-hidden bg-black border border-[var(--studio-border-strong)] shadow-2xl">
              <video
                ref={player}
                key={playerUrl}
                src={playerUrl}
                controls
                playsInline
                className="w-full h-full object-cover"
              />
            </div>
          ) : (
            <div className="mx-auto w-full max-w-[300px] aspect-[9/16] rounded-2xl border border-dashed border-[var(--studio-border-strong)] bg-[var(--studio-surface-2)]/60 flex items-center justify-center text-[13.5px] text-[var(--studio-muted)] px-5 text-center">
              Chưa có bản dựng để xem trước.
            </div>
          )}

          {/* Quick Actions neatly below player */}
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={onGoBackEdit}
              className="studio-btn-secondary inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-[12.5px] font-semibold cursor-pointer"
            >
              <PencilLine className="w-3.5 h-3.5" />
              <span>{isThreads ? "Sửa thẻ" : "Sửa cảnh"}</span>
            </button>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={Boolean(isRendering)}
              loadingText="Đang dựng..."
              icon={<RefreshCw className="w-3.5 h-3.5" />}
              onClick={onQuickRerender}
            >
              Dựng lại
            </LoadingButton>
            {srcWithBust ? (
              <a
                href={srcWithBust}
                download={`${slug}.mp4`}
                className="studio-btn-secondary inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-[12.5px] font-semibold"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Tải MP4</span>
              </a>
            ) : (
              <span className="studio-btn-secondary opacity-40 inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-xl text-[12.5px] font-semibold">
                <Download className="w-3.5 h-3.5" />
                <span>Tải MP4</span>
              </span>
            )}
          </div>
        </div>

        {/* Right Column: YouTube Details (Auto-save) + Single Vibrant Orange CTA */}
        <div className="lg:col-span-7 studio-card p-6 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <h3 className="text-[16px] font-semibold text-[var(--studio-title)]">Nội dung đăng YouTube</h3>
              <span className="text-[12px] text-[var(--studio-muted)]">
                {autoSaveState === "saving" ? "Đang lưu..." : autoSaveState === "saved" ? "✓ Tự động lưu" : ""}
              </span>
            </div>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={genSeoMut.isPending}
              loadingText="Đang viết lại..."
              icon={<Sparkles className="w-3.5 h-3.5 text-[var(--studio-accent)]" />}
              onClick={() => genSeoMut.mutate()}
            >
              Viết lại bằng AI
            </LoadingButton>
          </div>

          <div className="space-y-1.5">
            <div className="flex items-center justify-between gap-2">
              <label className="text-[13px] font-medium text-[var(--studio-text)]">Tiêu đề video</label>
              {tl && (
                <StatusBadge
                  tone={tl.passed ? "success" : "warning"}
                  label={`${tl.main_len}/60 ký tự · ${tl.passed ? "Đẹp trên di động" : "Hơi dài"}`}
                />
              )}
            </div>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="studio-input w-full px-3.5 py-2.5 text-[14.5px]"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-[13px] font-medium text-[var(--studio-text)]">Mô tả &amp; Hashtag</label>
            <textarea
              rows={8}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              className="studio-input w-full px-3.5 py-2.5 text-[14px] leading-relaxed"
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-[13px] font-medium text-[var(--studio-text)]">
              Bình luận đầu tiên (tự đăng khi video phát hành)
            </label>
            <input
              value={firstComment}
              onChange={(e) => setFirstComment(e.target.value)}
              placeholder="Đặt một câu hỏi mở để kéo bình luận..."
              className="studio-input w-full px-3.5 py-2.5 text-[14px]"
            />
          </div>

          {(qa?.status === "warning" || qa?.release_gate?.passed === false) && (
            <label className="flex gap-2.5 items-center text-[13px] text-[var(--studio-warning)] cursor-pointer">
              <input
                type="checkbox"
                checked={acceptWarning}
                onChange={(e) => setAcceptWarning(e.target.checked)}
                className="accent-[var(--studio-accent)] w-4 h-4"
              />
              Tôi đã xem các cảnh báo và đồng ý duyệt bản này.
            </label>
          )}

          <div className="pt-2">
            <LoadingButton
              disabled={
                !canApprove ||
                Boolean(isRendering) ||
                detail.needs_rerender ||
                (!!az && !az.passed) || ((qa?.status === "warning" || qa?.release_gate?.passed === false) && !acceptWarning)
              }
              loading={approveMut.isPending}
              loadingText="Đang duyệt..."
              className="w-full py-3.5 text-[15px]"
              onClick={() => approveMut.mutate()}
            >
              <span className="inline-flex items-center gap-2">
                Duyệt và chọn giờ đăng YouTube
                <ArrowRight className="w-4 h-4" />
              </span>
            </LoadingButton>
          </div>
        </div>
      </div>
    </div>
  );
}
