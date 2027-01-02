import {createRoot} from "react-dom/client";
import {BrowserRouter,Routes,Route,Navigate} from "react-router-dom";
import {QueryClient,QueryClientProvider} from "@tanstack/react-query";
import HistoryStudioPage from "./pages/HistoryStudioPage";
import SkillLibraryPage from "./pages/SkillLibraryPage";
import {useTheme} from "./hooks/useTheme";
import "./index.css";

function HistoryApp(){
  const {theme,toggleTheme}=useTheme();
  return <main className="studio-theme-scope mx-auto max-w-5xl p-4 sm:p-8">
    <button className="studio-btn-secondary rounded-xl px-3 py-2 text-sm mb-4" onClick={toggleTheme}>
      {theme==="light"?"Giao diện tối":"Giao diện sáng"}
    </button>
    <Routes>
      <Route path="/history" element={<HistoryStudioPage standalone/>}/>
      <Route path="/library/history" element={<SkillLibraryPage history standalone/>}/>
      <Route path="*" element={<Navigate to="/history" replace/>}/>
    </Routes>
  </main>;
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={new QueryClient()}><BrowserRouter><HistoryApp/></BrowserRouter></QueryClientProvider>
);
