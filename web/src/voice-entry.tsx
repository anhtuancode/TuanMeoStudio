import {createRoot} from "react-dom/client";
import VoiceStudio from "./components/VoiceStudio";
import "./index.css";

createRoot(document.getElementById("root")!).render(<div className="studio-theme-scope"><VoiceStudio/></div>);
