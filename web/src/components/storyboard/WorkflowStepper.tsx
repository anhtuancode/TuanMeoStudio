import { AudioLines, CalendarCheck2, Check, Clapperboard, FileText, Film, Image as ImageIcon } from "lucide-react";
import type { ReviewStatus } from "../../types";

export type WorkflowStep = "analysis" | "scenes" | "motion" | "render" | "review" | "publish";

const STEPS = [
  { key: "analysis", label: "Kịch bản", icon: FileText },
  { key: "scenes", label: "Hình ảnh", icon: ImageIcon },
  { key: "motion", label: "Chuyển động", icon: Film },
  { key: "render", label: "Âm thanh & dựng", icon: AudioLines },
  { key: "review", label: "Duyệt video", icon: Clapperboard },
  { key: "publish", label: "Đăng YouTube", icon: CalendarCheck2 },
] as const;

export function defaultStepFromStatus(status?: ReviewStatus, hasOutput?: boolean): WorkflowStep {
  if (status === "visual_approved") return "motion";
  if (status === "script_approved" || status === "images_ready") return "scenes";
  if (hasOutput) return status === "approved" ? "publish" : "review";
  return "analysis";
}

export function WorkflowStepper({
  activeStep,
  onSelectStep,
  readyStep,
  busy,
}: {
  activeStep: WorkflowStep;
  onSelectStep: (step: WorkflowStep) => void;
  readyStep: WorkflowStep;
  busy: boolean;
}) {
  const readyIndex = STEPS.findIndex((s) => s.key === readyStep);
  return (
    <nav
      aria-label="Quy trình tạo video"
      className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-1.5 rounded-2xl bg-[var(--studio-surface)] border border-[var(--studio-border)] p-1.5"
    >
      {STEPS.map(({ key, label, icon: Icon }, idx) => {
        const active = key === activeStep;
        const done = idx < readyIndex;
        return (
          <button
            key={key}
            type="button"
            aria-current={active ? "step" : undefined}
            disabled={busy || (idx > readyIndex && !(key === "render" && readyStep === "motion"))}
            onClick={() => onSelectStep(key)}
            className={`flex items-center gap-2 text-left px-3 py-2.5 rounded-xl text-[13px] font-semibold transition-all disabled:opacity-45 disabled:cursor-not-allowed cursor-pointer ${
              active
                ? "bg-[var(--studio-accent)] text-white shadow-[var(--studio-accent-glow)]"
                : done
                  ? "bg-[var(--studio-success-soft)] text-[var(--studio-success)] hover:brightness-110"
                  : "text-[var(--studio-muted)] hover:bg-[var(--studio-surface-2)] hover:text-[var(--studio-title)]"
            }`}
          >
            {done && !active ? (
              <Check className="w-4 h-4 shrink-0" strokeWidth={2.25} />
            ) : (
              <Icon className="w-4 h-4 shrink-0" strokeWidth={1.85} />
            )}
            <span className="truncate">{label}</span>
          </button>
        );
      })}
    </nav>
  );
}
