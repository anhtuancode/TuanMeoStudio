import { Link } from "react-router-dom";
import {
  Archive,
  ArchiveRestore,
  ArrowRight,
  CalendarPlus,
  CheckSquare,
  CopyPlus,
  ExternalLink,
  Film,
  ShieldAlert,
  Square,
  Trash2,
} from "lucide-react";
import { StatusBadge, type BadgeTone } from "../StatusBadge";
import { getStyleDisplayMeta } from "../../lib/styleMeta";
import type { DuplicateSlugInfo, ProjectPublishInfo, ProjectSummary } from "../../types";

function getPublishBadge(info?: ProjectPublishInfo): { tone: BadgeTone; label: string } {
  switch (info?.state) {
    case "public":
      return { tone: "success", label: "Đã công khai" };
    case "scheduled":
      return { tone: "info", label: "YouTube đã hẹn giờ" };
    case "uploading":
      return { tone: "info", label: "Đang tải lên" };
    case "private_draft":
      return { tone: "warning", label: "Bản nháp riêng tư" };
    case "unlisted":
      return { tone: "info", label: "Không công khai" };
    case "failed":
      return { tone: "danger", label: "Đăng lỗi" };
    default:
      return { tone: "neutral", label: "Chưa tải lên" };
  }
}

export function ProjectTableView({
  projects,
  publishMap,
  duplicatesBySlug,
  batchMode,
  selectedSlugs,
  busySlug,
  onToggleSelect,
  onToggleArchive,
  onRequestDelete,
  onCreateSequel,
  sequelBusySlug,
}: {
  projects: ProjectSummary[];
  publishMap: Record<string, ProjectPublishInfo>;
  duplicatesBySlug: Record<string, DuplicateSlugInfo>;
  batchMode: boolean;
  selectedSlugs: string[];
  busySlug: string | null;
  onToggleSelect: (slug: string) => void;
  onToggleArchive: (p: ProjectSummary) => void;
  onRequestDelete: (p: ProjectSummary) => void;
  onCreateSequel?: (slug: string) => void;
  sequelBusySlug?: string | null;
}) {
  return (
    <div className="rounded-2xl bg-white border border-[#E2E8F0] overflow-x-auto">
      <table className="w-full text-left text-xs">
        <thead className="bg-[#F8FAFC] border-b border-[#E2E8F0] text-[#64748B] font-semibold">
          <tr>
            {batchMode && <th className="py-3 pl-4 pr-2 w-10">Chọn</th>}
            <th className="py-3 px-4">Video</th>
            <th className="py-3 px-3">Phong cách</th>
            <th className="py-3 px-3">Tiến độ ảnh</th>
            <th className="py-3 px-3">Trạng thái YouTube</th>
            <th className="py-3 px-3">Chỉ số</th>
            <th className="py-3 px-4 text-right">Thao tác</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-[#F1F5F9]">
          {projects.map((p) => {
            const pub = publishMap[p.slug];
            const pubBadge = getPublishBadge(pub);
            const dup = duplicatesBySlug[p.slug];
            const pct =
              p.scene_count > 0 ? Math.min(100, Math.round((p.images_ready / p.scene_count) * 100)) : 0;
            const isSelected = selectedSlugs.includes(p.slug);
            const isReady = Boolean(p.has_vi_output || p.has_output);
            const styleMeta = getStyleDisplayMeta(p.style_ref);

            return (
              <tr key={p.slug} className="hover:bg-[#F8FAFC]/80 transition-colors">
                {batchMode && (
                  <td className="py-3 pl-4 pr-2">
                    <button
                      type="button"
                      onClick={() => onToggleSelect(p.slug)}
                      aria-label={`Chọn ${p.title}`}
                      className="text-[#4F46E5]"
                    >
                      {isSelected ? (
                        <CheckSquare className="w-4 h-4" strokeWidth={2} />
                      ) : (
                        <Square className="w-4 h-4 text-[#94A3B8]" strokeWidth={2} />
                      )}
                    </button>
                  </td>
                )}
                <td className="py-3 px-4">
                  <div className="flex items-center gap-3 min-w-[220px]">
                    <div className="w-16 h-10 rounded-lg bg-[#EEF2FF] overflow-hidden shrink-0 flex items-center justify-center">
                      {p.thumbnail_url ? (
                        <img src={p.thumbnail_url} alt={p.title} className="w-full h-full object-cover" />
                      ) : (
                        <Film className="w-4 h-4 text-[#4F46E5]" strokeWidth={1.75} />
                      )}
                    </div>
                    <div className="min-w-0">
                      <Link
                        to={`/projects/${encodeURIComponent(p.slug)}`}
                        className="font-bold text-[13px] text-[#0F172A] hover:text-[#4F46E5] line-clamp-1"
                      >
                        {p.title}
                      </Link>
                      <div className="flex flex-wrap items-center gap-1.5 mt-0.5 text-[11px] text-[#64748B]">
                        <span>{p.scene_count} cảnh</span>
                        {pub?.duration_s ? <span>• {Math.round(pub.duration_s)}s</span> : null}
                        {dup && (
                          <span
                            className={`inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-full font-semibold ${
                              dup.severity === "high"
                                ? "bg-[#FEE2E2] text-[#B91C1C]"
                                : "bg-[#FEF3C7] text-[#B45309]"
                            }`}
                          >
                            <ShieldAlert className="w-3 h-3" strokeWidth={2} />
                            Trùng {dup.max_similarity_pct}%
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                </td>
                <td className="py-3 px-3 whitespace-nowrap">
                  <span
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-semibold bg-[#F1F5F9] text-[#334155]"
                  >
                    <span
                      className="w-2 h-2 rounded-full"
                      style={{ backgroundColor: styleMeta.accent }}
                    />
                    {styleMeta.title}
                  </span>
                </td>
                <td className="py-3 px-3 whitespace-nowrap">
                  <div className="w-28 space-y-1">
                    <div className="flex justify-between text-[11px]">
                      <span>
                        {p.images_ready}/{p.scene_count} ảnh
                      </span>
                      <span className={pct === 100 ? "text-[#15803D] font-semibold" : "text-[#B45309] font-semibold"}>
                        {pct}%
                      </span>
                    </div>
                    <div className="w-full h-1.5 rounded-full bg-[#F1F5F9] overflow-hidden">
                      <div
                        className={`h-full rounded-full ${pct === 100 ? "bg-[#15803D]" : "bg-[#4F46E5]"}`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                </td>
                <td className="py-3 px-3 whitespace-nowrap">
                  <StatusBadge tone={pubBadge.tone} label={pubBadge.label} />
                </td>
                <td className="py-3 px-3 whitespace-nowrap tabular-nums text-[#334155]">
                  {pub?.views !== null && pub?.views !== undefined ? (
                    <div>
                      <div className="font-semibold">{pub.views.toLocaleString("vi-VN")} view</div>
                      {pub.avg_view_percentage && pub.avg_view_percentage > 0 ? (
                        <div className="text-[11px] text-[#64748B]">
                          Giữ chân {pub.avg_view_percentage.toFixed(1)}%
                        </div>
                      ) : null}
                    </div>
                  ) : (
                    <span className="text-[#94A3B8]">—</span>
                  )}
                </td>
                <td className="py-3 px-4 whitespace-nowrap">
                  <div className="flex items-center justify-end gap-1.5">
                    {pub?.state === "private_draft" && pub.youtube_video_id && (
                      <a
                        href={`https://studio.youtube.com/video/${encodeURIComponent(pub.youtube_video_id)}/edit`}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#FEF3C7] text-[#B45309] hover:bg-[#FDE68A] font-semibold"
                      >
                        <ExternalLink className="w-3 h-3" strokeWidth={2} />
                        YT Studio
                      </a>
                    )}
                    {onCreateSequel && (isReady || pub?.state === "public") && (
                      <button
                        type="button"
                        disabled={sequelBusySlug === p.slug}
                        onClick={() => onCreateSequel(p.slug)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#DCFCE7] text-[#15803D] hover:bg-[#BBF7D0] disabled:opacity-60 font-semibold"
                        title="Tạo kịch bản Phần tiếp theo giữ nguyên nhân vật"
                      >
                        <CopyPlus className="w-3 h-3" strokeWidth={2} />
                        {sequelBusySlug === p.slug ? "Đang tạo..." : "Phần 2"}
                      </button>
                    )}
                    {isReady && (!pub || pub.state === "unscheduled") && (
                      <Link
                        to={`/projects/${encodeURIComponent(p.slug)}?step=review`}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-[#EEF2FF] text-[#4F46E5] hover:bg-[#E0E7FF] font-semibold"
                      >
                        <CalendarPlus className="w-3 h-3" strokeWidth={2} />
                        Duyệt & đăng
                      </Link>
                    )}
                    <Link
                      to={`/projects/${encodeURIComponent(p.slug)}`}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg border border-[#E2E8F0] text-[#334155] hover:bg-[#F1F5F9] font-semibold"
                    >
                      Mở
                      <ArrowRight className="w-3 h-3" strokeWidth={2} />
                    </Link>
                    <button
                      type="button"
                      disabled={busySlug === p.slug}
                      onClick={() => onToggleArchive(p)}
                      title={p.archived ? "Khôi phục" : "Tạm cất"}
                      className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#F1F5F9]"
                    >
                      {p.archived ? (
                        <ArchiveRestore className="w-3.5 h-3.5" strokeWidth={1.75} />
                      ) : (
                        <Archive className="w-3.5 h-3.5" strokeWidth={1.75} />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => onRequestDelete(p)}
                      title="Xóa dự án"
                      className="p-1.5 rounded-lg text-[#64748B] hover:bg-[#FEE2E2] hover:text-[#B91C1C]"
                    >
                      <Trash2 className="w-3.5 h-3.5" strokeWidth={1.75} />
                    </button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
