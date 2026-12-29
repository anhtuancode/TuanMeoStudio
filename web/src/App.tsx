import { lazy, Suspense, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { GlobalJobWidget } from "./components/GlobalJobWidget";
import { TopProgressBar } from "./components/LoadingUI";
import { readNavMode, StudioNav, type NavMode } from "./components/StudioNav";
import { useJobEvents } from "./hooks/useJobEvents";
import { useTheme } from "./hooks/useTheme";
import AnalyticsDashboardPage from "./pages/AnalyticsDashboardPage";
import LibraryPage from "./pages/LibraryPage";
const StageLibrary = lazy(() => import('./pages/StageLibrary'));
import DashboardPage from "./pages/DashboardPage";
import StylesPage from "./pages/StylesPage";
import ContentStudioPage from "./pages/ContentStudioPage";
import ThreadsStudioPage from "./pages/ThreadsStudioPage";
import StoryboardPage from "./pages/StoryboardPage";
import YouTubePage from "./pages/YouTubePage";
import QueuePage from "./pages/QueuePage";
import SettingsPage from "./pages/SettingsPage";

export default function App() {
  const { connected, liveLogs } = useJobEvents();
  const { theme, toggleTheme } = useTheme();
  const [navMode, setNavMode] = useState<NavMode>(() => readNavMode());

  return (
    <div className="studio-canvas studio-theme-scope min-h-screen flex flex-col md:flex-row bg-[var(--studio-bg)] text-[var(--studio-text)]">
      <TopProgressBar />
      <StudioNav
        mode={navMode}
        onChangeMode={setNavMode}
        theme={theme}
        onToggleTheme={toggleTheme}
      />

      <main
        className={`flex-1 min-w-0 p-4 sm:p-6 md:p-8 w-full mx-auto transition-all ${
          navMode === "dock" ? "max-w-[1440px] pb-32" : "max-w-[1380px] pb-24"
        }`}
      >
        <Routes>
          <Route path="/" element={<AnalyticsDashboardPage />} />
          <Route path="/library" element={<LibraryPage />} />
          <Route path="/library/3d" element={<Suspense fallback={<p>Đang tải kho 3D…</p>}><StageLibrary /></Suspense>} />
          <Route path="/videos" element={<DashboardPage />} />
          <Route path="/styles" element={<StylesPage />} />
          <Route path="/new" element={<ContentStudioPage />} />
          <Route path="/threads" element={<ThreadsStudioPage />} />
          <Route path="/projects/:slug" element={<StoryboardPage />} />
          <Route path="/youtube" element={<YouTubePage />} />
          <Route path="/calendar" element={<Navigate to="/youtube" replace />} />
          <Route path="/analytics" element={<Navigate to="/" replace />} />
          <Route path="/queue" element={<QueuePage liveLogs={liveLogs} />} />
          <Route path="/settings" element={<SettingsPage liveConnected={connected} />} />
        </Routes>
      </main>

      <GlobalJobWidget liveLogs={liveLogs} dockMode={navMode === "dock"} />
    </div>
  );
}
