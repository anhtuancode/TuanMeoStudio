import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import {
  ChevronDown,
  ChevronUp,
  ChevronsLeft,
  ChevronsRight,
  Clapperboard,
  FolderKanban,
  Layers,
  LayoutGrid,
  Mic,
  Moon,
  PanelBottom,
  PanelLeft,
  Settings as SettingsIcon,
  Store,
  Sun,
} from "lucide-react";
import { api } from "../api";
import type { StudioTheme } from "../hooks/useTheme";
import { StudioLogo } from "./StudioLogo";

export type NavMode = "expanded" | "collapsed" | "dock";

const NAV_STORAGE_KEY = "tuanmeo_nav_mode";
const DOCK_HIDDEN_KEY = "tuanmeo_dock_hidden";

export function readNavMode(): NavMode {
  try {
    const raw = window.localStorage.getItem(NAV_STORAGE_KEY);
    if (raw === "collapsed" || raw === "dock" || raw === "expanded") return raw;
  } catch {
    // ignore
  }
  return "expanded";
}

type NavEntry = {
  to: string;
  label: string;
  icon: typeof LayoutGrid;
  end: boolean;
  badgeType?: "projects" | "new";
};

const NAV_GROUPS: { title: string; items: NavEntry[] }[] = [
  {
    title: "Sản xuất",
    items: [
      { to: "/", label: "Tổng quan", icon: LayoutGrid, end: true },
      { to: "/new", label: "Tạo video", icon: Clapperboard, end: false },
      { to: "/videos", label: "Dự án", icon: FolderKanban, end: false, badgeType: "projects" },
      { to: "/voice", label: "Phòng thu", icon: Mic, end: false },
    ],
  },
  {
    title: "Skill & Tài nguyên",
    items: [
      { to: "/skills", label: "Cửa hàng Skill", icon: Store, end: true, badgeType: "new" },
      { to: "/library", label: "Kho tài nguyên", icon: Layers, end: false },
    ],
  },
];

const FLAT_NAV = NAV_GROUPS.flatMap((g) => g.items);

export function StudioNav({
  mode,
  onChangeMode,
  theme,
  onToggleTheme,
}: {
  mode: NavMode;
  onChangeMode: (next: NavMode) => void;
  theme: StudioTheme;
  onToggleTheme: () => void;
}) {
  const location = useLocation();
  const [dockHidden, setDockHidden] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem(DOCK_HIDDEN_KEY) === "1";
    } catch {
      return false;
    }
  });

  const projectsQ = useQuery({
    queryKey: ["projects"],
    queryFn: api.listProjects,
    staleTime: 30_000,
  });
  const historyQ = useQuery<{ exports: { id: string }[] }>({
    queryKey: ["history-exports"],
    queryFn: async () => {
      const r = await fetch("/api/history/exports");
      return r.ok ? r.json() : { exports: [] };
    },
    staleTime: 30_000,
  });
  const overviewQ = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => api.getDashboardOverview(),
    staleTime: 30_000,
  });

  const activeProjectsCount =
    (projectsQ.data?.projects ?? []).filter((p) => !p.archived).length +
    (historyQ.data?.exports ?? []).length;
  const activeChannel =
    overviewQ.data?.channels?.find((c) => c.id === overviewQ.data?.selected_channel_id) ??
    overviewQ.data?.channels?.[0];

  useEffect(() => {
    try {
      window.localStorage.setItem(NAV_STORAGE_KEY, mode);
    } catch {
      // ignore
    }
  }, [mode]);

  useEffect(() => {
    try {
      window.localStorage.setItem(DOCK_HIDDEN_KEY, dockHidden ? "1" : "0");
    } catch {
      // ignore
    }
  }, [dockHidden]);

  const isItemActive = (to: string, end: boolean) => {
    if (to === "/new" && (location.pathname === "/history" || location.pathname.startsWith("/threads"))) return true;
    if (to === "/library" && location.pathname.startsWith("/library")) return true;
    if (to === "/videos" && location.pathname.startsWith("/projects/")) return true;
    if (end) return location.pathname === to;
    return location.pathname === to || location.pathname.startsWith(`${to}/`);
  };

  if (mode === "dock") {
    return (
      <div
        className="fixed bottom-5 left-1/2 -translate-x-1/2 z-40 flex flex-col items-center gap-1.5"
        role="region"
        aria-label="Thanh điều hướng nổi"
      >
        <button
          type="button"
          onClick={() => setDockHidden((v) => !v)}
          title={dockHidden ? "Hiện thanh điều hướng" : "Thu gọn thanh điều hướng"}
          aria-label={dockHidden ? "Hiện thanh điều hướng" : "Thu gọn thanh điều hướng"}
          className="px-3.5 py-0.5 rounded-full bg-[var(--studio-surface)]/90 backdrop-blur-md border border-[var(--studio-border-strong)] text-[var(--studio-muted)] hover:text-[var(--studio-title)] shadow-md transition-colors"
        >
          {dockHidden ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>

        {!dockHidden && (
          <nav
            aria-label="Điều hướng chính"
            className="flex items-center gap-1 px-2.5 py-2 rounded-2xl bg-[var(--studio-surface)]/92 backdrop-blur-md border border-[var(--studio-border-strong)] shadow-2xl"
          >
            {FLAT_NAV.map(({ to, label, icon: Icon, end }) => {
              const active = isItemActive(to, end);
              return (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  title={label}
                  aria-label={label}
                  aria-current={active ? "page" : undefined}
                  className={`w-10 h-10 rounded-xl grid place-items-center transition-all ${
                    active
                      ? "bg-[var(--studio-accent)] text-white shadow-[var(--studio-accent-glow)]"
                      : "text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
                  }`}
                >
                  <Icon className="w-[18px] h-[18px]" strokeWidth={1.9} />
                </NavLink>
              );
            })}

            <span className="w-px h-6 bg-[var(--studio-border-strong)] mx-1" aria-hidden="true" />

            <button
              type="button"
              onClick={onToggleTheme}
              title={theme === "dark" ? "Chuyển sang giao diện Sáng" : "Chuyển sang giao diện Tối"}
              aria-label={theme === "dark" ? "Chuyển sang giao diện Sáng" : "Chuyển sang giao diện Tối"}
              className="w-10 h-10 rounded-xl grid place-items-center text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] transition-colors"
            >
              {theme === "dark" ? <Sun className="w-[18px] h-[18px]" /> : <Moon className="w-[18px] h-[18px]" />}
            </button>

            <NavLink
              to="/settings"
              title="Cài đặt"
              aria-label="Cài đặt"
              className={({ isActive }) =>
                `w-10 h-10 rounded-xl grid place-items-center transition-colors ${
                  isActive
                    ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)]"
                    : "text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
                }`
              }
            >
              <SettingsIcon className="w-[18px] h-[18px]" strokeWidth={1.8} />
            </NavLink>

            <button
              type="button"
              onClick={() => onChangeMode("expanded")}
              title="Chuyển về thanh bên"
              aria-label="Chuyển về thanh bên"
              className="w-10 h-10 rounded-xl grid place-items-center text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] transition-colors"
            >
              <PanelLeft className="w-[18px] h-[18px]" strokeWidth={1.8} />
            </button>
          </nav>
        )}
      </div>
    );
  }

  const collapsed = mode === "collapsed";

  return (
    <aside
      className={`w-full border-b md:border-b-0 md:border-r border-[var(--studio-border)] bg-[var(--studio-sidebar)] flex flex-col shrink-0 transition-all duration-200 md:sticky md:top-0 md:h-screen ${
        collapsed ? "md:w-[68px]" : "md:w-[244px]"
      }`}
    >
      {/* Brand Header */}
      <div
        className={`px-3.5 pt-4 pb-3 flex items-center ${
          collapsed ? "md:flex-col md:gap-3 justify-between" : "justify-between gap-2"
        }`}
      >
        <NavLink to="/" className="flex items-center gap-2.5 min-w-0">
          <StudioLogo className="w-8 h-8 shrink-0" />
          {!collapsed && (
            <span className="font-bold text-[15px] leading-tight text-[var(--studio-title)] truncate">
              Tuấn Mèo Studio
            </span>
          )}
        </NavLink>

        <button
          type="button"
          onClick={() => onChangeMode(collapsed ? "expanded" : "collapsed")}
          title={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          aria-label={collapsed ? "Mở rộng thanh bên" : "Thu gọn thanh bên"}
          className="hidden md:grid w-7 h-7 rounded-lg place-items-center text-[var(--studio-muted)] hover:text-[var(--studio-title)] hover:bg-[var(--studio-surface-2)] transition-colors shrink-0"
        >
          {collapsed ? <ChevronsRight className="w-4 h-4" /> : <ChevronsLeft className="w-4 h-4" />}
        </button>
      </div>

      {/* Active Channel Pill */}
      {!collapsed && (
        <div className="hidden md:block px-3 pb-3">
          <NavLink
            to="/settings"
            className="flex items-center justify-between gap-2 px-3 py-2 rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/70 hover:border-[var(--studio-border-strong)] transition-colors text-[12.5px]"
          >
            <span className="flex items-center gap-2 min-w-0">
              <span className="w-2 h-2 rounded-full bg-[var(--studio-success)] shrink-0" />
              <span className="text-[var(--studio-title)] font-medium truncate">
                Kênh: {activeChannel?.title || "Studio Local"}
              </span>
            </span>
            <ChevronDown className="w-3.5 h-3.5 text-[var(--studio-muted)] shrink-0" />
          </NavLink>
        </div>
      )}

      {/* Grouped Navigation */}
      <nav
        className="px-2.5 pb-3 flex md:flex-col gap-1 md:gap-4 overflow-x-auto md:overflow-y-auto flex-1"
        aria-label="Điều hướng chính"
      >
        {NAV_GROUPS.map((group) => (
          <div key={group.title} className="flex md:flex-col gap-1 shrink-0">
            {!collapsed && (
              <div className="hidden md:block px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[var(--studio-muted)]/80">
                {group.title}
              </div>
            )}
            {group.items.map(({ to, label, icon: Icon, end, badgeType }) => {
              const active = isItemActive(to, end);
              return (
                <NavLink
                  key={to}
                  to={to}
                  end={end}
                  title={collapsed ? label : undefined}
                  aria-current={active ? "page" : undefined}
                  className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-[13.5px] whitespace-nowrap transition-colors shrink-0 ${
                    collapsed ? "md:justify-center md:px-0 md:w-11 md:h-11 md:mx-auto" : ""
                  } ${
                    active
                      ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] font-semibold"
                      : "text-[var(--studio-muted)] font-medium hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
                  }`}
                >
                  <Icon className="w-[17px] h-[17px] shrink-0" strokeWidth={1.85} />
                  {!collapsed && (
                    <>
                      <span className="flex-1 truncate">{label}</span>
                      {badgeType === "projects" && activeProjectsCount > 0 && (
                        <span className="px-1.5 py-0.5 rounded-md text-[11px] font-semibold bg-[var(--studio-surface-2)] text-[var(--studio-text)] tabular-nums">
                          {activeProjectsCount}
                        </span>
                      )}
                      {badgeType === "new" && (
                        <span className="px-1.5 py-0.5 rounded-md text-[10.5px] font-semibold bg-[var(--studio-accent-soft)] text-[var(--studio-accent)]">
                          Mới
                        </span>
                      )}
                    </>
                  )}
                </NavLink>
              );
            })}
          </div>
        ))}
      </nav>

      {/* Sidebar Footer */}
      <div className="hidden md:flex flex-col gap-2.5 p-3 border-t border-[var(--studio-border)]">
        {!collapsed && (
          <div className="rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/70 p-3 space-y-2">
            <div className="flex items-center justify-between text-[12px]">
              <span className="text-[var(--studio-muted)] font-medium">Chế độ chạy</span>
              <span className="font-semibold text-[var(--studio-success)]">API 0đ · Local</span>
            </div>
            <div className="w-full h-1.5 rounded-full bg-[var(--studio-border)] overflow-hidden">
              <div className="h-full w-full rounded-full bg-[var(--studio-accent)]" />
            </div>
            <div className="text-[11px] text-[var(--studio-muted)]">
              VieNeu-TTS · FFmpeg · Remotion
            </div>
          </div>
        )}

        <div className={`flex items-center gap-1.5 ${collapsed ? "flex-col" : ""}`}>
          <NavLink
            to="/settings"
            title="Cài đặt"
            aria-label="Cài đặt"
            className={({ isActive }) =>
              `flex items-center gap-2 rounded-xl text-[13px] font-medium transition-colors ${
                collapsed ? "w-11 h-10 justify-center" : "flex-1 px-2.5 py-2"
              } ${
                isActive
                  ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] font-semibold"
                  : "text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
              }`
            }
          >
            <SettingsIcon className="w-4 h-4 shrink-0" strokeWidth={1.75} />
            {!collapsed && <span>Cài đặt</span>}
          </NavLink>

          <button
            type="button"
            onClick={onToggleTheme}
            title={theme === "dark" ? "Chuyển sang giao diện Sáng" : "Chuyển sang giao diện Tối"}
            aria-label={theme === "dark" ? "Chuyển sang giao diện Sáng" : "Chuyển sang giao diện Tối"}
            className={`grid place-items-center rounded-xl text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] transition-colors ${
              collapsed ? "w-11 h-10" : "w-9 h-9 shrink-0"
            }`}
          >
            {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>

          <button
            type="button"
            onClick={() => onChangeMode("dock")}
            title="Chuyển sang Dock"
            aria-label="Chuyển sang Dock"
            className={`grid place-items-center rounded-xl text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)] transition-colors ${
              collapsed ? "w-11 h-10" : "w-9 h-9 shrink-0"
            }`}
          >
            <PanelBottom className="w-4 h-4" strokeWidth={1.75} />
          </button>
        </div>

        {!collapsed && (
          <div className="flex items-center gap-2.5 px-2 pt-1.5 border-t border-[var(--studio-border)]">
            <div className="w-8 h-8 rounded-full bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] font-bold text-xs grid place-items-center shrink-0">
              TM
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-[12.5px] font-semibold text-[var(--studio-title)] truncate">Tuấn Mèo</div>
              <div className="text-[11px] text-[var(--studio-muted)] truncate">Studio Local</div>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
