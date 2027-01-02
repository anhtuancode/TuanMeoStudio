import { useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  CheckSquare,
  Download,
  Image as ImageIcon,
  Layers,
  LayoutGrid,
  List,
  Plus,
  Search,
  Trash2,
  X,
} from "lucide-react";
import { api } from "../api";
import { ProjectTableView } from "../components/dashboard/ProjectTableView";
import { LoadingButton, PageSkeleton } from "../components/LoadingUI";
import { ToastStack, useToast } from "../components/Toast";
import { getStyleDisplayMeta } from "../lib/styleMeta";
import { projectActivity, projectHistory, type ProjectFilter } from "../lib/projectActivity";

const tabs = [
  ["needs", "Cần xử lý"], ["in_progress", "Đang làm"], ["scheduled", "Đã hẹn giờ"],
  ["published", "Đã đăng"], ["all", "Tất cả"],
] as const;

export default function DashboardPage() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const { toasts, showToast, dismiss } = useToast(3500);

  const { data, isLoading, error } = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
  });
  type HistoryExport = {
    id: string; folder: string; variant: string; title: string;
    duration_s: number; size_mb: number; qa_status: string; updated_at: number;
    video_url: string; thumb_url?: string | null; captions_url?: string | null;
    srt_url?: string | null; chapters_url?: string | null; youtube_url?: string | null;
  };
  const historyExportsQ = useQuery<{ exports: HistoryExport[] }>({
    queryKey: ["history-exports"],
    queryFn: async () => {
      const r = await fetch("/api/history/exports");
      if (!r.ok) return { exports: [] };
      return r.json();
    },
    staleTime: 15_000,
  });
  const [previewHistory, setPreviewHistory] = useState<HistoryExport | null>(null);
  const [params, setParams] = useSearchParams();
  const channel = params.get("channel") || "";
  const requested = params.get("filter");
  const filter: ProjectFilter = requested === "archived" ? requested :
    tabs.find(([key]) => key === requested)?.[0] ?? (channel ? "all" : "needs");
  const schedulesQ = useQuery({
    queryKey: ["schedules", "projects", channel],
    queryFn: () => api.listSchedules(undefined, true, channel),
    refetchInterval: query => query.state.data?.schedules.some(s =>
      s.status === "UPLOADING" || s.youtube_upload_status === "uploaded") ? 5000 : 60000,
  });
  const channelsQ = useQuery({ queryKey: ["youtube-channels"], queryFn: api.listYouTubeChannels });
  const channels = new Map(channelsQ.data?.channels.map(c => [c.id, c.title]));
  const history = useMemo(() => projectHistory(schedulesQ.data?.schedules ?? []), [schedulesQ.data]);
  const setFilter = (key: ProjectFilter) => {
    setParams(prev => {
      const next = new URLSearchParams(prev);
      next.set("filter", key);
      return next;
    });
    setSelectedSlugs([]);
  };

  const [query, setQuery] = useState("");
  const [styleFilter, setStyleFilter] = useState<string>("all");
  const [viewMode, setViewMode] = useState<"grid" | "table">("table");
  const [batchMode, setBatchMode] = useState(false);
  const [selectedSlugs, setSelectedSlugs] = useState<string[]>([]);
  const [busySlug, setBusySlug] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<{ slugs: string[]; titles: string[] } | null>(null);
  const [forceDelete, setForceDelete] = useState(false);
  const [deleteErr, setDeleteErr] = useState<string | null>(null);
  const allProjects = useMemo(() => (data?.projects ?? []).filter(p => !channel || history.has(p.slug)),
    [data, channel, history]);
  const archivedCount = allProjects.filter(p => p.archived).length;
  const activities = useMemo(() => new Map(allProjects.map(p =>
    [p.slug, projectActivity(p, history.get(p.slug) ?? [])])), [allProjects, history]);
  const counts = { needs: 0, in_progress: 0, scheduled: 0, published: 0, all: 0 };
  for (const p of allProjects) {
    if (p.archived) continue;
    counts.all++;
    counts[activities.get(p.slug)!.filter]++;
  }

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
      if (q && ![p.title, p.slug, ...(history.get(p.slug) ?? []).flatMap(s =>
        [s.title, s.youtube_video_id ?? ""])].some(value => value.toLowerCase().includes(q))) return false;
      if (styleFilter !== "all" && p.style_ref !== styleFilter) return false;
      if (filter === "archived") return Boolean(p.archived);
      return !p.archived && (filter === "all" || activities.get(p.slug)?.filter === filter);
    });
    return list.sort((a, b) => {
      const left = activities.get(a.slug)?.main;
      const right = activities.get(b.slug)?.main;
      if (filter === "scheduled") return (left?.youtube_publish_at ?? "").localeCompare(right?.youtube_publish_at ?? "");
      const date = (entry: typeof left, timestamp: number) => entry ? Date.parse(entry.updated_at) : timestamp * 1000;
      return date(right, b.updated_at) - date(left, a.updated_at);
    });
  }, [allProjects, query, styleFilter, filter, history, activities]);

  const invalidateDashboard = () => {
    qc.invalidateQueries({ queryKey: ["projects"] });
    qc.invalidateQueries({ queryKey: ["dashboard-overview"] });
    qc.invalidateQueries({ queryKey: ["schedules"] });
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

  const checkQa = useMutation({
    mutationFn: (slug: string) => api.triggerStage(slug, "qa", { lang: "vi" }),
    onSuccess: (_, slug) => {
      qc.invalidateQueries({ queryKey: ["jobs"] });
      navigate(`/projects/${encodeURIComponent(slug)}?step=review`);
    },
    onError: (err) => showToast(err.message, "error"),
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

  const isViewingArchived = filter === "archived";

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">Dự án</h1>
        <div className="flex flex-wrap items-center gap-2">
          <label className="relative">
            <Search size={16} className="absolute left-3 top-1/2 -translate-y-1/2 text-[var(--studio-muted)]" />
            <input type="search" placeholder="Tìm dự án hoặc mã video" aria-label="Tìm dự án"
              className="studio-input pl-9 pr-3 py-2 text-[13px] w-56 sm:w-64" value={query}
              onChange={e => { setQuery(e.target.value); setSelectedSlugs([]); }} />
          </label>
          <Link
            to="/new"
            className="studio-btn-primary inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-[13.5px] font-semibold"
          >
            <Plus className="w-4 h-4" strokeWidth={2.2} />
            Tạo video mới
          </Link>
        </div>
      </div>
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          {tabs.map(([key, label]) => {
            const active = filter === key;
            return (
              <button
                key={key} aria-pressed={active}
                type="button"
                onClick={() => setFilter(key)}
                className={`px-3.5 py-2 rounded-full text-[13px] font-semibold transition-colors cursor-pointer ${
                  active
                    ? "bg-[var(--studio-title)] text-[var(--studio-bg)]"
                    : "bg-[var(--studio-surface)] border border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
                }`}
              >
                {label} ({counts[key]})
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
          {(channels.size > 1 || channel) && <select aria-label="Lọc theo kênh" value={channel}
            className="studio-input px-3 py-2 text-[13px] max-w-48"
            onChange={e => {
              setSelectedSlugs([]);
              setParams(e.target.value ? { channel: e.target.value, filter: "all" } : { filter: "all" });
            }}>
            <option value="">Tất cả kênh</option>
            {channel && !channels.has(channel) && <option value={channel}>{channel}</option>}
            {[...channels].map(([id, title]) => <option key={id} value={id}>{title}</option>)}
          </select>}
          {styleOptions.length > 0 && (
            <select
              value={styleFilter}
              onChange={e => { setStyleFilter(e.target.value); setSelectedSlugs([]); }}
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
              aria-label="Xem dạng lưới" aria-pressed={viewMode === "grid"}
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
              aria-label="Xem danh sách" aria-pressed={viewMode === "table"}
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

      {schedulesQ.isError && <p role="alert" className="text-sm text-[var(--studio-danger)]">
        Chưa tải được trạng thái YouTube. <button type="button" onClick={() => schedulesQ.refetch()}>Thử lại</button>
      </p>}
      {isLoading || schedulesQ.isLoading ? <PageSkeleton variant="grid" count={3} /> :
        !error && !schedulesQ.isError && (projects.length ? (
          <div className={viewMode === "grid"
            ? "grid gap-4 sm:grid-cols-2 xl:grid-cols-3"
            : "studio-card divide-y divide-[var(--studio-border)]"}>
            {projects.map(p => <ProjectTableView key={p.slug} project={p} activity={activities.get(p.slug)!}
              channels={channels} grid={viewMode === "grid"} batch={batchMode}
              selected={selectedSlugs.includes(p.slug)} busy={busySlug === p.slug || sequelMut.isPending || checkQa.isPending}
              onCheckQa={() => checkQa.mutate(p.slug)}
              onSelect={() => toggleSelect(p.slug)}
              onArchive={() => archiveOneMut.mutate({ slug: p.slug, archived: !p.archived })}
              onDelete={() => {
                setForceDelete(false);
                setDeleteErr(null);
                setDeleteTarget({ slugs: [p.slug], titles: [p.title] });
              }}
              onSequel={() => sequelMut.mutate(p.slug)} />)}
          </div>
        ) : (
          <div className="studio-card p-8 text-center text-sm text-[var(--studio-muted)]">
            {filter === "needs" && !query && styleFilter === "all" ? "Không có dự án cần xử lý." : "Không tìm thấy dự án."}
            {filter !== "all" && <button className="ml-2 text-[var(--studio-accent)] font-semibold"
              type="button" onClick={() => setFilter("all")}>Xem tất cả</button>}
          </div>
        ))}

      {/* Miêu Sử Quán (History) Exports */}
      {(() => {
        const q = query.trim().toLowerCase();
        const showHistory = (styleFilter === "all" || styleFilter === "history") && !channel && filter !== "archived" && filter !== "scheduled" && filter !== "published";
        const hList = showHistory ? (historyExportsQ.data?.exports ?? []).filter(h => !q || h.title.toLowerCase().includes(q) || h.folder.toLowerCase().includes(q) || h.variant.toLowerCase().includes(q)) : [];
        if (!hList.length) return null;
        return (
          <section className="space-y-3 pt-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="studio-section-title">Miêu Sử Quán · Video lịch sử</h2>
                <span className="studio-badge">{hList.length} bản</span>
              </div>
              <Link to="/history" className="text-xs font-semibold text-[var(--studio-accent)] hover:underline">
                Mở trình dựng Miêu Sử Quán →
              </Link>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {hList.map(h => {
                const mins = Math.floor(h.duration_s / 60);
                const secs = Math.round(h.duration_s % 60);
                return (
                  <article key={h.id} className="studio-card overflow-hidden flex flex-col">
                    <div className="relative aspect-video bg-[var(--studio-surface-2)] overflow-hidden">
                      {h.thumb_url ? (
                        <img src={h.thumb_url} alt={h.title} className="w-full h-full object-cover" />
                      ) : (
                        <div className="w-full h-full grid place-items-center text-[var(--studio-muted)] text-xs">16:9</div>
                      )}
                      <span className="absolute top-2 left-2 px-2 py-0.5 rounded-full bg-black/65 text-white text-[11px] font-semibold">
                        {h.variant === "film" ? "20 phút" : h.variant === "film-25" ? "25 phút" : h.variant === "film-30" ? "30 phút" : h.variant}
                      </span>
                      {h.qa_status === "passed" && (
                        <span className="absolute top-2 right-2 px-2 py-0.5 rounded-full bg-[var(--studio-success)] text-white text-[10.5px] font-semibold">
                          QA đạt
                        </span>
                      )}
                    </div>
                    <div className="p-3.5 space-y-2.5 flex-1 flex flex-col justify-between">
                      <div>
                        <h3 className="font-semibold text-[14px] text-[var(--studio-title)] line-clamp-2">{h.title}</h3>
                        <p className="text-xs text-[var(--studio-muted)] mt-1">
                          {mins}:{String(secs).padStart(2, "0")} · {h.size_mb} MB · {h.folder}
                        </p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2 pt-1">
                        <button type="button" onClick={() => setPreviewHistory(h)} className="studio-btn-primary rounded-lg px-3 py-1.5 text-xs font-semibold cursor-pointer">
                          Xem video
                        </button>
                        <a href={h.video_url} download className="studio-btn-secondary rounded-lg px-3 py-1.5 text-xs font-medium inline-flex items-center gap-1">
                          <Download className="w-3.5 h-3.5" /> MP4
                        </a>
                        {h.srt_url && (
                          <a href={h.srt_url} download className="studio-file-chip !py-1.5 !px-2.5 !text-xs">SRT</a>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>
        );
      })()}

      {previewHistory && (
        <div
          className="fixed inset-0 z-50 bg-black/45 backdrop-blur-[2px] flex justify-end"
          role="dialog"
          aria-modal="true"
          onClick={() => setPreviewHistory(null)}
        >
          <aside
            className="w-full max-w-[460px] h-full bg-[var(--studio-surface)] border-l border-[var(--studio-border)] shadow-2xl flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="p-4 sm:p-5 border-b border-[var(--studio-border)] flex items-start justify-between gap-3">
              <div className="min-w-0 space-y-1">
                <div className="flex items-center gap-2 text-[11.5px] font-semibold">
                  <span className="text-[var(--studio-muted)]">#{previewHistory.variant}</span>
                  <span className="px-2 py-0.5 rounded-full bg-[var(--studio-success-soft)] text-[var(--studio-success)]">
                    {previewHistory.qa_status === "passed" ? "QA đạt" : "Đã xuất"}
                  </span>
                </div>
                <h2 className="font-bold text-[15.5px] text-[var(--studio-title)] leading-snug">
                  {previewHistory.title}
                </h2>
              </div>
              <button
                type="button"
                onClick={() => setPreviewHistory(null)}
                aria-label="Đóng"
                className="p-1.5 rounded-lg text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)]"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-4 sm:p-5 space-y-4 overflow-y-auto flex-1">
              <video
                src={previewHistory.video_url}
                controls
                autoPlay
                className="w-full rounded-xl bg-black aspect-video border border-[var(--studio-border)]"
              >
                {previewHistory.captions_url && (
                  <track kind="subtitles" srcLang="vi" label="Tiếng Việt" src={previewHistory.captions_url} default />
                )}
              </video>

              <div className="space-y-2">
                <h3 className="text-[13px] font-bold text-[var(--studio-title)]">
                  Kết quả kiểm tra tự động (Auto-QA)
                </h3>
                <div className="rounded-xl p-3 bg-[var(--studio-success-soft)] text-[var(--studio-success)] text-[12.5px] font-medium">
                  ✓ Trạng thái QA: {previewHistory.qa_status === "passed" ? "Đạt chuẩn xuất bản (1920×1080 · 30fps)" : previewHistory.qa_status}
                </div>
                <div className="rounded-xl p-3 bg-[var(--studio-surface-2)] border border-[var(--studio-border)] text-[12.5px] text-[var(--studio-text)]">
                  Thời lượng: {Math.floor(previewHistory.duration_s / 60)}:{String(Math.round(previewHistory.duration_s % 60)).padStart(2, "0")} · Dung lượng: {previewHistory.size_mb} MB
                </div>
              </div>

              <div className="space-y-2">
                <h3 className="text-[13px] font-bold text-[var(--studio-title)]">Tệp đóng gói</h3>
                <div className="flex flex-wrap gap-2">
                  <a href={previewHistory.video_url} download className="studio-file-chip">film.mp4</a>
                  {previewHistory.srt_url && <a href={previewHistory.srt_url} download className="studio-file-chip">subtitles.srt</a>}
                  {previewHistory.chapters_url && <a href={previewHistory.chapters_url} download className="studio-file-chip">chapters.txt</a>}
                  {previewHistory.youtube_url && <a href={previewHistory.youtube_url} download className="studio-file-chip">youtube.txt</a>}
                </div>
              </div>
            </div>

            <div className="p-4 border-t border-[var(--studio-border)] flex items-center gap-2.5">
              <Link
                to="/history"
                className="studio-btn-secondary flex-1 text-center py-2.5 rounded-xl text-[13px] font-semibold"
              >
                Mở trình dựng
              </Link>
              <a
                href={previewHistory.video_url}
                download
                className="studio-btn-primary flex-1 text-center py-2.5 rounded-xl text-[13px] font-semibold"
              >
                Tải video MP4
              </a>
            </div>
          </aside>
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
