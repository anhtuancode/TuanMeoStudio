import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowRight,
  CheckSquare,
  CopyPlus,
  Download,
  Film,
  Image as ImageIcon,
  Layers,
  LayoutGrid,
  List,
  MoreHorizontal,
  Plus,
  Search,
  Square,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api";
import { ProjectTableView } from "../components/dashboard/ProjectTableView";
import { LoadingButton, PageSkeleton } from "../components/LoadingUI";
import { StatusBadge, type BadgeTone } from "../components/StatusBadge";
import { ToastStack, useToast } from "../components/Toast";
import { getStyleDisplayMeta } from "../lib/styleMeta";
import { formatDurationClock } from "../lib/viLabels";
import type { ProjectPublishInfo, ProjectSummary } from "../types";

type FilterKey = "all" | "in_progress" | "ready" | "published" | "archived";

function isProjectPublished(pub?: ProjectPublishInfo): boolean {
  return Boolean(
    pub &&
      (pub.state === "public" ||
        pub.state === "scheduled" ||
        pub.state === "unlisted" ||
        pub.state === "private_draft" ||
        pub.state === "uploading")
  );
}

function getSingleCardBadge(
  p: ProjectSummary,
  pub?: ProjectPublishInfo,
  pct = 0
): { tone: BadgeTone; label: string } {
  if (pub?.state === "public") return { tone: "success", label: "Đã đăng" };
  if (pub?.state === "scheduled") return { tone: "info", label: "Đã hẹn giờ" };
  if (pub?.state === "uploading") return { tone: "info", label: "Đang tải lên" };
  if (pub?.state === "private_draft") return { tone: "warning", label: "Bản nháp" };
  if (pub?.state === "unlisted") return { tone: "info", label: "Không công khai" };
  if (pub?.state === "failed") return { tone: "danger", label: "Cần xem lại" };
  const qa = p.overall_qa_status || p.qa_status;
  if (qa === "failed") return { tone: "danger", label: "Cần sửa" };
  if (p.needs_rerender) return { tone: "warning", label: "Cần dựng lại" };
  if (p.engine === "threads_gameplay") return p.has_vi_output
    ? { tone: "info", label: "Đã dựng" } : { tone: "info", label: "Bàn dựng Threads" };
  if (p.has_vi_output || p.has_output) return { tone: "success", label: "Sẵn sàng đăng" };
  return { tone: "warning", label: `Đang làm · ${pct}%` };
}

function getSortTier(p: ProjectSummary): number {
  if (p.has_vi_output || p.has_output) return 0;
  if (p.images_ready > 0) return 1;
  return 2;
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { toasts, showToast, dismiss } = useToast(3500);

  const { data, isLoading, error } = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });
  const overviewQ = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => api.getDashboardOverview(),
  });

  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState<FilterKey>("all");
  const [styleFilter, setStyleFilter] = useState<string>("all");
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [batchMode, setBatchMode] = useState(false);
  const [selectedSlugs, setSelectedSlugs] = useState<string[]>([]);
  const [busySlug, setBusySlug] = useState<string | null>(null);
  const [openMenuSlug, setOpenMenuSlug] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<{ slugs: string[]; titles: string[] } | null>(null);
  const [forceDelete, setForceDelete] = useState(false);
  const [deleteErr, setDeleteErr] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!openMenuSlug) return;
    const onDocClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setOpenMenuSlug(null);
      }
    };
    document.addEventListener("mousedown", onDocClick);
    return () => document.removeEventListener("mousedown", onDocClick);
  }, [openMenuSlug]);

  const allProjects = data?.projects ?? [];
  const activeProjects = useMemo(() => allProjects.filter((p) => !p.archived), [allProjects]);
  const archivedCount = useMemo(
    () => allProjects.filter((p) => Boolean(p.archived)).length,
    [allProjects]
  );

  const publishMap = overviewQ.data?.project_publish_map ?? {};
  const duplicatesBySlug = overviewQ.data?.duplicates?.by_slug ?? {};

  const counts = useMemo(() => {
    let inProg = 0;
    let ready = 0;
    let pub = 0;
    for (const p of activeProjects) {
      const info = publishMap[p.slug];
      if (isProjectPublished(info)) {
        pub += 1;
      } else if (p.has_vi_output || p.has_output) {
        ready += 1;
      } else {
        inProg += 1;
      }
    }
    return { all: activeProjects.length, in_progress: inProg, ready, published: pub };
  }, [activeProjects, publishMap]);

  const styleOptions = useMemo(() => {
    const set = new Set<string>();
    for (const p of allProjects) {
      if (p.style_ref) set.add(p.style_ref);
    }
    return Array.from(set).sort();
  }, [allProjects]);

  const projects = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = allProjects.filter((p) => {
      const matchText = !q || p.title.toLowerCase().includes(q);
      if (!matchText) return false;
      if (styleFilter !== "all" && (p.style_ref || "unknown") !== styleFilter) return false;
      const isArchived = Boolean(p.archived);
      if (filter === "archived") return isArchived;
      if (isArchived) return false;
      const pub = publishMap[p.slug];
      const published = isProjectPublished(pub);
      const ready = Boolean(p.has_vi_output || p.has_output);
      if (filter === "published") return published;
      if (filter === "ready") return ready && !published;
      if (filter === "in_progress") return !ready && !published;
      return true;
    });
    return [...list].sort((a, b) => {
      const tierDiff = getSortTier(a) - getSortTier(b);
      if (tierDiff !== 0) return tierDiff;
      return (b.updated_at || 0) - (a.updated_at || 0);
    });
  }, [allProjects, query, filter, styleFilter, publishMap]);

  const invalidateDashboard = () => {
    qc.invalidateQueries({ queryKey: ["projects"] });
    qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
  };

  const sequelMut = useMutation({
    mutationFn: (slug: string) => api.getSequelSeed(slug),
    onSuccess: (seed) => navigate("/new", { state: { sequelSeed: seed } }),
    onError: (err) => showToast(`Chưa tạo được Phần 2: ${(err as Error).message}`, "error"),
  });

  const archiveOneMut = useMutation({
    mutationFn: ({ slug, archived }: { slug: string; archived: boolean }) =>
      api.patchProjectMeta(slug, { archived }),
    onMutate: ({ slug }) => setBusySlug(slug),
    onSuccess: (res) => {
      invalidateDashboard();
      showToast(res.archived ? "Đã tạm cất video." : "Đã khôi phục video về Kho.");
    },
    onError: (err) => showToast(`Chưa thực hiện được: ${(err as Error).message}`, "error"),
    onSettled: () => setBusySlug(null),
  });

  const batchArchiveMut = useMutation({
    mutationFn: (archived: boolean) => api.batchArchive(selectedSlugs, archived),
    onSuccess: (res) => {
      invalidateDashboard();
      setBatchMode(false);
      setSelectedSlugs([]);
      showToast(
        res.archived
          ? `Đã tạm cất ${res.updated_slugs.length} video.`
          : `Đã khôi phục ${res.updated_slugs.length} video.`
      );
    },
    onError: (err) => showToast(`Chưa thực hiện được: ${(err as Error).message}`, "error"),
  });

  const confirmDeleteMut = useMutation({
    mutationFn: async () => {
      if (!deleteTarget) return { deleted: 0, skipped: [] as Array<{ slug: string; reason: string }> };
      if (deleteTarget.slugs.length === 1) {
        await api.deleteProject(deleteTarget.slugs[0], forceDelete);
        return { deleted: 1, skipped: [] };
      }
      const res = await api.batchDeleteProjects(deleteTarget.slugs, forceDelete);
      return { deleted: res.deleted_slugs.length, skipped: res.skipped };
    },
    onSuccess: (res) => {
      invalidateDashboard();
      qc.invalidateQueries({ queryKey: ["jobs"] });
      if (res.skipped.length > 0 && res.deleted === 0) {
        setDeleteErr(res.skipped[0].reason);
        return;
      }
      setDeleteTarget(null);
      setForceDelete(false);
      setDeleteErr(null);
      setSelectedSlugs([]);
      setBatchMode(false);
      showToast(
        res.skipped.length > 0
          ? `Đã xóa ${res.deleted} video (giữ an toàn ${res.skipped.length} video đang có lịch YouTube).`
          : `Đã xóa vĩnh viễn ${res.deleted} video.`
      );
    },
    onError: (err) => setDeleteErr((err as Error).message),
  });

  const batchImagesMut = useMutation({
    mutationFn: () => api.batchImages({ slugs: selectedSlugs }),
    onSuccess: (res) => {
      setBatchMode(false);
      setSelectedSlugs([]);
      qc.invalidateQueries({ queryKey: ["jobs"] });
      showToast(`Đang tạo ảnh cho ${res.queued_slugs.length} video.`, "info");
    },
    onError: (err) => setNotice(`Chưa tạo ảnh được: ${(err as Error).message}`),
  });

  const batchRenderMut = useMutation({
    mutationFn: () => api.batchRender({ slugs: selectedSlugs, lang: "vi" }),
    onSuccess: (res) => {
      setBatchMode(false);
      setSelectedSlugs([]);
      qc.invalidateQueries({ queryKey: ["jobs"] });
      showToast(`Đang dựng ${res.queued_slugs.length} video.`, "info");
    },
    onError: (err) => setNotice(`Chưa dựng video hàng loạt được: ${(err as Error).message}`),
  });

  const toggleSelect = (slug: string) => {
    setSelectedSlugs((prev) =>
      prev.includes(slug) ? prev.filter((s) => s !== slug) : [...prev, slug]
    );
  };

  const toggleSelectAllVisible = () => {
    const visible = projects.map((p) => p.slug);
    const allSelected = visible.length > 0 && visible.every((s) => selectedSlugs.includes(s));
    if (allSelected) {
      setSelectedSlugs((prev) => prev.filter((s) => !visible.includes(s)));
    } else {
      setSelectedSlugs(Array.from(new Set([...selectedSlugs, ...visible])));
    }
  };

  const MAIN_TABS: Array<{ key: FilterKey; label: string; count: number }> = [
    { key: "all", label: "Tất cả", count: counts.all },
    { key: "in_progress", label: "Đang làm", count: counts.in_progress },
    { key: "ready", label: "Đã dựng", count: counts.ready },
    { key: "published", label: "Đã đăng", count: counts.published },
  ];

  const isViewingArchived = filter === "archived";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">Kho video</h1>
          <p className="text-[14px] text-[var(--studio-muted)] mt-1">
            Quản lý, chỉnh sửa và đăng tải các video ngắn của bạn
          </p>
        </div>
        <Link
          to="/new"
          className="studio-btn-primary inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-[13.5px] font-semibold"
        >
          <Plus className="w-4 h-4" strokeWidth={2.2} />
          Tạo video mới
        </Link>
      </div>

      {/* 4 Clean Filter Tabs + Search + Style + Grid/Table */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {MAIN_TABS.map((t) => {
            const active = filter === t.key;
            return (
              <button
                key={t.key}
                type="button"
                onClick={() => setFilter(t.key)}
                className={`px-3.5 py-2 rounded-full text-[13px] font-semibold transition-colors cursor-pointer ${
                  active
                    ? "bg-[var(--studio-title)] text-[var(--studio-bg)]"
                    : "bg-[var(--studio-surface)] border border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                }`}
              >
                {t.label} ({t.count})
              </button>
            );
          })}
          {archivedCount > 0 && (
            <button
              type="button"
              onClick={() => setFilter(isViewingArchived ? "all" : "archived")}
              className={`px-3 py-2 rounded-full text-[12.5px] font-medium transition-colors cursor-pointer ${
                isViewingArchived
                  ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] border border-[var(--studio-accent-border)]"
                  : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}
            >
              Đã tạm cất ({archivedCount})
            </button>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search
              className="w-4 h-4 text-[var(--studio-muted)] absolute left-3 top-1/2 -translate-y-1/2"
              strokeWidth={1.75}
            />
            <input
              type="search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Tìm video..."
              aria-label="Tìm theo tên video"
              className="studio-input pl-9 pr-3 py-2 text-[13px] w-48 sm:w-56"
            />
          </div>

          {styleOptions.length > 0 && (
            <select
              value={styleFilter}
              onChange={(e) => setStyleFilter(e.target.value)}
              aria-label="Lọc theo phong cách"
              className="studio-input px-3 py-2 text-[13px] font-medium"
            >
              <option value="all">Tất cả kiểu</option>
              {styleOptions.map((s) => (
                <option key={s} value={s}>
                  {getStyleDisplayMeta(s).title}
                </option>
              ))}
            </select>
          )}

          <div className="inline-flex rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface)] p-0.5">
            <button
              type="button"
              onClick={() => setViewMode("grid")}
              aria-label="Xem dạng lưới"
              className={`p-2 rounded-lg transition-colors cursor-pointer ${
                viewMode === "grid"
                  ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)]"
                  : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}
            >
              <LayoutGrid className="w-4 h-4" strokeWidth={1.75} />
            </button>
            <button
              type="button"
              onClick={() => setViewMode("table")}
              aria-label="Xem dạng bảng"
              className={`p-2 rounded-lg transition-colors cursor-pointer ${
                viewMode === "table"
                  ? "bg-[var(--studio-surface-2)] text-[var(--studio-title)]"
                  : "text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}
            >
              <List className="w-4 h-4" strokeWidth={1.75} />
            </button>
          </div>

          <button
            type="button"
            onClick={() => {
              setBatchMode((v) => !v);
              if (batchMode) setSelectedSlugs([]);
            }}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-[13px] font-medium border transition-colors cursor-pointer ${
              batchMode
                ? "bg-[var(--studio-accent-soft)] border-[var(--studio-accent-border)] text-[var(--studio-accent)]"
                : "bg-[var(--studio-surface)] border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
            }`}
          >
            <CheckSquare className="w-3.5 h-3.5" strokeWidth={1.85} />
            Chọn nhiều
          </button>
        </div>
      </div>

      {/* Batch Action Bar */}
      {batchMode && (
        <div className="studio-card p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3 text-[13.5px]">
            <span className="font-semibold text-[var(--studio-title)]">
              Đã chọn <span className="text-[var(--studio-accent)]">{selectedSlugs.length}</span> video
            </span>
            <button
              type="button"
              onClick={toggleSelectAllVisible}
              className="text-[13px] font-semibold text-[var(--studio-accent)] hover:underline cursor-pointer"
            >
              {projects.length > 0 && projects.every((p) => selectedSlugs.includes(p.slug))
                ? "Bỏ chọn tất cả"
                : "Chọn tất cả"}
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <a
              href={api.getAllMissingPromptsExportUrl(selectedSlugs.length > 0 ? selectedSlugs : undefined)}
              download="mo_ta_anh_con_thieu.txt"
              className="studio-btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-[12.5px] font-semibold"
            >
              <Download className="w-3.5 h-3.5" />
              Tải mô tả ảnh
            </a>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={batchImagesMut.isPending}
              disabled={selectedSlugs.length === 0}
              icon={<ImageIcon className="w-3.5 h-3.5" />}
              onClick={() => batchImagesMut.mutate()}
            >
              Tạo ảnh tự động
            </LoadingButton>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={batchRenderMut.isPending}
              disabled={selectedSlugs.length === 0}
              icon={<Layers className="w-3.5 h-3.5" />}
              onClick={() => batchRenderMut.mutate()}
            >
              Dựng hàng loạt
            </LoadingButton>
            <LoadingButton
              size="sm"
              variant="secondary"
              loading={batchArchiveMut.isPending}
              disabled={selectedSlugs.length === 0}
              icon={isViewingArchived ? <ArchiveRestore className="w-3.5 h-3.5" /> : <Archive className="w-3.5 h-3.5" />}
              onClick={() => batchArchiveMut.mutate(!isViewingArchived)}
            >
              {isViewingArchived ? "Khôi phục" : "Tạm cất"}
            </LoadingButton>
            <LoadingButton
              size="sm"
              variant="danger"
              disabled={selectedSlugs.length === 0}
              icon={<Trash2 className="w-3.5 h-3.5" />}
              onClick={() => {
                const chosen = allProjects.filter((p) => selectedSlugs.includes(p.slug));
                setForceDelete(false);
                setDeleteErr(null);
                setDeleteTarget({
                  slugs: chosen.map((p) => p.slug),
                  titles: chosen.map((p) => p.title),
                });
              }}
            >
              Xóa
            </LoadingButton>
          </div>
        </div>
      )}

      {notice && (
        <div
          role="status"
          className="px-4 py-3 rounded-xl bg-[var(--studio-accent-soft)] border border-[var(--studio-accent-border)] text-[13.5px] font-medium text-[var(--studio-title)] flex items-center justify-between gap-2"
        >
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice(null)} aria-label="Đóng" className="p-0.5 rounded">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {error && (
        <div className="px-4 py-3 rounded-xl bg-[var(--studio-danger-soft)] border border-[var(--studio-danger)]/30 text-[var(--studio-danger)] text-[13.5px]">
          Không thể tải danh sách video: {(error as Error).message}
        </div>
      )}

      {/* Grid / Table */}
      {isLoading ? (
        <PageSkeleton variant="grid" count={6} />
      ) : viewMode === "table" && projects.length > 0 ? (
        <ProjectTableView
          projects={projects}
          publishMap={publishMap}
          duplicatesBySlug={duplicatesBySlug}
          batchMode={batchMode}
          selectedSlugs={selectedSlugs}
          busySlug={busySlug}
          onToggleSelect={toggleSelect}
          onToggleArchive={(p) => archiveOneMut.mutate({ slug: p.slug, archived: !p.archived })}
          onRequestDelete={(p) => {
            setForceDelete(false);
            setDeleteErr(null);
            setDeleteTarget({ slugs: [p.slug], titles: [p.title] });
          }}
          onCreateSequel={(slug) => sequelMut.mutate(slug)}
          sequelBusySlug={sequelMut.isPending ? (sequelMut.variables ?? null) : null}
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
          {projects.map((p) => {
            const pub = publishMap[p.slug];
            const pct =
              p.scene_count > 0 ? Math.min(100, Math.round((p.images_ready / p.scene_count) * 100)) : 0;
            const badge = getSingleCardBadge(p, pub, pct);
            const thumbSrc =
              p.thumbnail_url ||
              (pub?.youtube_video_id
                ? `https://i.ytimg.com/vi/${pub.youtube_video_id}/hqdefault.jpg`
                : null);
            const styleMeta = getStyleDisplayMeta(p.style_ref);
            const isReady = Boolean(p.has_vi_output || p.has_output);
            const isSelected = selectedSlugs.includes(p.slug);
            const durText = formatDurationClock(pub?.duration_s);
            const isMenuOpen = openMenuSlug === p.slug;

            return (
              <article
                key={p.slug}
                onClick={batchMode ? () => toggleSelect(p.slug) : undefined}
                className={`group studio-card overflow-hidden transition-all flex flex-col ${
                  batchMode ? "cursor-pointer" : ""
                } ${
                  isSelected
                    ? "border-[var(--studio-accent)] ring-2 ring-[var(--studio-accent-soft)]"
                    : "hover:border-[var(--studio-border-strong)]"
                }`}
              >
                {/* Clean Thumbnail: max 1 status badge (top-right) + duration (bottom-right) */}
                <Link
                  to={batchMode ? "#" : `/projects/${encodeURIComponent(p.slug)}`}
                  onClick={(e) => {
                    if (batchMode) e.preventDefault();
                  }}
                  className="aspect-[16/10] bg-[var(--studio-surface-2)] relative flex items-center justify-center overflow-hidden"
                >
                  {thumbSrc ? (
                    <img
                      src={thumbSrc}
                      alt={p.title}
                      loading="lazy"
                      className="w-full h-full object-cover group-hover:scale-[1.03] transition-transform duration-300"
                    />
                  ) : (
                    <div className="flex flex-col items-center gap-1.5 text-[var(--studio-muted)]">
                      <Film className="w-8 h-8" strokeWidth={1.6} />
                      <span className="text-[12.5px]">Chưa có ảnh bìa</span>
                    </div>
                  )}

                  {batchMode && (
                    <span
                      className={`absolute top-3 left-3 w-7 h-7 rounded-lg flex items-center justify-center border shadow ${
                        isSelected
                          ? "bg-[var(--studio-accent)] border-[var(--studio-accent)] text-white"
                          : "bg-black/60 border-white/25 text-white"
                      }`}
                    >
                      {isSelected ? <CheckSquare className="w-4 h-4" /> : <Square className="w-4 h-4" />}
                    </span>
                  )}

                  <StatusBadge
                    tone={badge.tone}
                    label={badge.label}
                    className="absolute top-3 right-3 backdrop-blur-md shadow"
                  />

                  {durText && (
                    <span className="absolute bottom-2.5 right-3 px-2 py-0.5 rounded-md bg-black/75 text-white text-[11.5px] font-semibold tabular-nums">
                      {durText}
                    </span>
                  )}
                </Link>

                {/* Body */}
                <div className="p-4 flex-1 flex flex-col">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-[var(--studio-muted)]">
                    {styleMeta.title}
                  </div>

                  <Link
                    to={batchMode ? "#" : `/projects/${encodeURIComponent(p.slug)}`}
                    onClick={(e) => {
                      if (batchMode) e.preventDefault();
                    }}
                    className="mt-1.5 font-semibold text-[15.5px] leading-snug text-[var(--studio-title)] hover:text-[var(--studio-accent)] transition-colors line-clamp-2 min-h-[44px]"
                  >
                    {p.title}
                  </Link>

                  {!isReady && p.engine !== "threads_gameplay" && (
                    <div className="mt-3 w-full h-1.5 rounded-full bg-[var(--studio-surface-2)] overflow-hidden">
                      <div
                        className="h-full rounded-full bg-[var(--studio-accent)] transition-all"
                        style={{ width: `${Math.max(6, pct)}%` }}
                      />
                    </div>
                  )}

                  {/* Footer: 1 Primary Action Link (left) + 1 Overflow Menu ••• (right) */}
                  <div className="mt-auto pt-4 flex items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        if (batchMode) {
                          toggleSelect(p.slug);
                          return;
                        }
                        navigate(
                          isReady
                            ? `/projects/${encodeURIComponent(p.slug)}?step=review`
                            : `/projects/${encodeURIComponent(p.slug)}`
                        );
                      }}
                      className={`inline-flex items-center gap-1 text-[13.5px] font-semibold transition-colors cursor-pointer ${
                        isReady
                          ? "text-[var(--studio-accent)] hover:text-[var(--studio-accent-hover)]"
                          : "text-[var(--studio-text)] hover:text-[var(--studio-title)]"
                      }`}
                    >
                      <span>{batchMode ? (isSelected ? "Đã chọn" : "Chọn video") : isReady ? "Duyệt & đăng" : "Tiếp tục sửa"}</span>
                      {!batchMode && <ArrowRight className="w-3.5 h-3.5" strokeWidth={2} />}
                    </button>

                    {!batchMode && (
                      <div className="relative" ref={isMenuOpen ? menuRef : null}>
                        <button
                          type="button"
                          aria-label={`Tùy chọn cho ${p.title}`}
                          aria-expanded={isMenuOpen}
                          onClick={(e) => {
                            e.stopPropagation();
                            setOpenMenuSlug(isMenuOpen ? null : p.slug);
                          }}
                          className="w-8 h-8 rounded-lg grid place-items-center text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] transition-colors cursor-pointer"
                        >
                          <MoreHorizontal className="w-4 h-4" />
                        </button>

                        {isMenuOpen && (
                          <div className="absolute right-0 bottom-10 z-30 w-44 rounded-xl bg-[var(--studio-surface)] border border-[var(--studio-border-strong)] shadow-2xl p-1.5 space-y-0.5 text-[13px]">
                            <button
                              type="button"
                              onClick={() => {
                                setOpenMenuSlug(null);
                                sequelMut.mutate(p.slug);
                              }}
                              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[var(--studio-text)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] cursor-pointer"
                            >
                              <CopyPlus className="w-3.5 h-3.5 text-[var(--studio-success)]" />
                              <span>Làm phần 2</span>
                            </button>
                            <button
                              type="button"
                              disabled={busySlug === p.slug}
                              onClick={() => {
                                setOpenMenuSlug(null);
                                archiveOneMut.mutate({ slug: p.slug, archived: !p.archived });
                              }}
                              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[var(--studio-text)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] cursor-pointer"
                            >
                              {p.archived ? (
                                <ArchiveRestore className="w-3.5 h-3.5 text-[var(--studio-muted)]" />
                              ) : (
                                <Archive className="w-3.5 h-3.5 text-[var(--studio-muted)]" />
                              )}
                              <span>{p.archived ? "Khôi phục" : "Tạm cất"}</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setOpenMenuSlug(null);
                                setForceDelete(false);
                                setDeleteErr(null);
                                setDeleteTarget({ slugs: [p.slug], titles: [p.title] });
                              }}
                              className="w-full flex items-center gap-2 px-2.5 py-2 rounded-lg text-[var(--studio-danger)] hover:bg-[var(--studio-danger-soft)] cursor-pointer"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                              <span>Xóa vĩnh viễn</span>
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      {!isLoading && projects.length === 0 && (
        <div className="rounded-2xl border border-dashed border-[var(--studio-border-strong)] bg-[var(--studio-surface)] p-10 text-center text-[14px] text-[var(--studio-muted)]">
          Không tìm thấy video nào khớp bộ lọc hiện tại.
        </div>
      )}

      {/* Confirm Permanent Delete Modal */}
      {deleteTarget && (
        <div
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-xs flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
        >
          <div className="w-full max-w-md studio-card shadow-2xl p-6 space-y-4">
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <div className="w-10 h-10 rounded-xl bg-[var(--studio-danger-soft)] text-[var(--studio-danger)] flex items-center justify-center shrink-0">
                  <Trash2 className="w-5 h-5" strokeWidth={2} />
                </div>
                <div>
                  <h2 className="text-[16px] font-bold text-[var(--studio-title)]">Xác nhận xóa vĩnh viễn</h2>
                  <p className="text-[13px] text-[var(--studio-muted)] mt-0.5">
                    Thao tác này sẽ xóa toàn bộ tệp của video và không thể hoàn tác.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                aria-label="Đóng"
                className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="rounded-xl bg-[var(--studio-input)] border border-[var(--studio-border)] p-3 text-[13px] text-[var(--studio-title)] max-h-36 overflow-y-auto space-y-1">
              {deleteTarget.titles.map((t, i) => (
                <div key={i} className="font-medium">
                  • {t}
                </div>
              ))}
            </div>

            {deleteErr && (
              <div className="rounded-xl bg-[var(--studio-warning-soft)] border border-[var(--studio-warning)]/35 p-3 text-[13px] text-[var(--studio-warning)] space-y-2">
                <div className="font-medium">{deleteErr}</div>
                {deleteErr.includes("lịch đăng") && (
                  <label className="flex items-center gap-2 font-semibold cursor-pointer">
                    <input
                      type="checkbox"
                      checked={forceDelete}
                      onChange={(e) => setForceDelete(e.target.checked)}
                      className="accent-[var(--studio-danger)] w-4 h-4"
                    />
                    Tôi hiểu và vẫn muốn xóa video đã có lịch YouTube
                  </label>
                )}
              </div>
            )}

            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setDeleteTarget(null)}
                className="studio-btn-secondary px-4 py-2 rounded-xl text-[13px] font-semibold cursor-pointer"
              >
                Hủy
              </button>
              <LoadingButton
                size="sm"
                variant="danger"
                loading={confirmDeleteMut.isPending}
                loadingText="Đang xóa..."
                icon={<Trash2 className="w-3.5 h-3.5" />}
                onClick={() => confirmDeleteMut.mutate()}
              >
                Xóa vĩnh viễn
              </LoadingButton>
            </div>
          </div>
        </div>
      )}

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}
