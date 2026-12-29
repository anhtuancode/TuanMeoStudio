import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  ChevronDown,
  ChevronUp,
  ChevronsLeft,
  ChevronsRight,
  Clapperboard,
  FolderKanban,
  LayoutGrid,
  Images,
  Moon,
  PanelBottom,
  PanelLeft,
  Settings as SettingsIcon,
  Sun,
  Youtube,
} from "lucide-react";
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

const NAV_ITEMS = [
  { to: "/", label: "Tổng quan", icon: LayoutGrid, end: true },
  { to: "/new", label: "Tạo video mới", icon: Clapperboard, end: false },
  { to: "/videos", label: "Kho video", icon: FolderKanban, end: false },
  { to: "/library", label: "Kho tài nguyên 2D", icon: Images, end: true },
  { to: "/library/3d", label: "Kho tài nguyên 3D", icon: Images, end: true },
  { to: "/youtube", label: "Phát hành", icon: Youtube, end: false },
] as const;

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
    if (end) return location.pathname === to;
    if (to === "/new" && location.pathname.startsWith("/threads")) return true;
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
            {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => {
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
        collapsed ? "md:w-[68px]" : "md:w-[240px]"
      }`}
    >
      {/* Brand Header */}
      <div
        className={`px-3.5 py-4 flex items-center ${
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

      {/* Main 4 Navigation Items */}
      <nav
        className="px-2.5 pb-3 flex md:flex-col gap-1 overflow-x-auto md:overflow-y-auto flex-1"
        aria-label="Điều hướng chính"
      >
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => {
          const active = isItemActive(to, end);
          return (
            <NavLink
              key={to}
              to={to}
              end={end}
              title={collapsed ? label : undefined}
              aria-current={active ? "page" : undefined}
              className={`flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-[13.5px] whitespace-nowrap transition-colors shrink-0 ${
                collapsed ? "md:justify-center md:px-0 md:w-11 md:h-11 md:mx-auto" : ""
              } ${
                active
                  ? "bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] font-semibold"
                  : "text-[var(--studio-muted)] font-medium hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
              }`}
            >
              <Icon className="w-[18px] h-[18px] shrink-0" strokeWidth={1.85} />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          );
        })}
      </nav>

      {/* Sidebar Footer */}
      <div className="hidden md:flex flex-col gap-2 p-2.5 border-t border-[var(--studio-border)]">
        <button
          type="button"
          onClick={() => onChangeMode("dock")}
          title="Chuyển sang Dock"
          aria-label="Chuyển sang Dock"
          className={`flex items-center justify-center gap-2 rounded-xl border border-[var(--studio-border-strong)] bg-[var(--studio-surface-2)] text-[var(--studio-text)] hover:bg-[var(--studio-surface-hover)] hover:text-[var(--studio-title)] text-xs font-medium transition-colors ${
            collapsed ? "w-11 h-10 mx-auto" : "w-full px-3 py-2"
          }`}
        >
          <PanelBottom className="w-4 h-4 shrink-0" strokeWidth={1.75} />
          {!collapsed && <span>Chuyển sang Dock</span>}
        </button>

        <div className={`flex items-center gap-1.5 ${collapsed ? "flex-col" : ""}`}>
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

          <NavLink
            to="/settings"
            title="Cài đặt"
            aria-label="Cài đặt"
            className={({ isActive }) =>
              `flex items-center justify-center gap-2 rounded-xl text-xs font-medium transition-colors ${
                collapsed ? "w-11 h-10" : "flex-1 px-3 py-2"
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
        </div>
      </div>
    </aside>
  );
}
