import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

export type ToastTone = "success" | "error" | "info";

export interface ToastItem {
  id: number;
  message: string;
  tone: ToastTone;
}

export function useToast(durationMs = 3000) {
  const [toasts, setToasts] = useState<ToastItem[]>([]);
  const nextId = useRef(1);
  const timers = useRef<Map<number, number>>(new Map());

  const dismiss = useCallback((id: number) => {
    const t = timers.current.get(id);
    if (t) {
      window.clearTimeout(t);
      timers.current.delete(id);
    }
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const showToast = useCallback(
    (message: string, tone: ToastTone = "success") => {
      const id = nextId.current++;
      setToasts((prev) => [...prev.slice(-3), { id, message, tone }]);
      const timer = window.setTimeout(() => {
        timers.current.delete(id);
        setToasts((prev) => prev.filter((item) => item.id !== id));
      }, durationMs);
      timers.current.set(id, timer);
    },
    [durationMs]
  );

  useEffect(() => {
    const map = timers.current;
    return () => {
      map.forEach((t) => window.clearTimeout(t));
      map.clear();
    };
  }, []);

  return { toasts, showToast, dismiss };
}

export function ToastStack({
  toasts,
  onDismiss,
}: {
  toasts: ToastItem[];
  onDismiss: (id: number) => void;
}) {
  if (toasts.length === 0) return null;

  return (
    <div
      className="fixed top-5 right-5 z-50 flex flex-col gap-2 max-w-sm w-[calc(100vw-2.5rem)] pointer-events-none"
      aria-live="polite"
      role="status"
    >
      {toasts.map((t) => {
        const styles =
          t.tone === "success"
            ? "border-[var(--studio-success)]/35 bg-[var(--studio-surface)] text-[var(--studio-title)]"
            : t.tone === "error"
              ? "border-[var(--studio-danger)]/40 bg-[var(--studio-surface)] text-[var(--studio-title)]"
              : "border-[var(--studio-accent-border)] bg-[var(--studio-surface)] text-[var(--studio-title)]";
        const Icon =
          t.tone === "success" ? CheckCircle2 : t.tone === "error" ? AlertCircle : Info;
        const iconColor =
          t.tone === "success"
            ? "text-[var(--studio-success)]"
            : t.tone === "error"
              ? "text-[var(--studio-danger)]"
              : "text-[var(--studio-accent)]";

        return (
          <div
            key={t.id}
            className={`pointer-events-auto rounded-xl border px-3.5 py-2.5 shadow-xl backdrop-blur-md flex items-start gap-2.5 text-[13px] font-medium ${styles}`}
          >
            <Icon className={`w-4 h-4 shrink-0 mt-0.5 ${iconColor}`} strokeWidth={2} />
            <span className="flex-1 leading-relaxed">{t.message}</span>
            <button
              type="button"
              onClick={() => onDismiss(t.id)}
              aria-label="Đóng thông báo"
              className="p-0.5 rounded text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
            >
              <X className="w-3.5 h-3.5" strokeWidth={2} />
            </button>
          </div>
        );
      })}
    </div>
  );
}
