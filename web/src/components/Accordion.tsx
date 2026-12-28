import { useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";

export function Accordion({
  title,
  subtitle,
  defaultOpen = false,
  children,
  className = "",
  headerClassName = "",
}: {
  title: string;
  subtitle?: string;
  defaultOpen?: boolean;
  children: ReactNode;
  className?: string;
  headerClassName?: string;
}) {
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div
      className={`rounded-xl border border-[var(--studio-border)] bg-[var(--studio-surface-2)]/60 overflow-hidden ${className}`}
    >
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
        className={`w-full flex items-center justify-between gap-3 px-4 py-3 text-left text-[13px] font-semibold text-[var(--studio-text)] hover:bg-[var(--studio-surface-hover)]/70 transition-colors cursor-pointer ${headerClassName}`}
      >
        <div className="min-w-0">
          <div className="truncate">{title}</div>
          {subtitle && (
            <div className="text-[12px] font-normal text-[var(--studio-muted)] mt-0.5">{subtitle}</div>
          )}
        </div>
        <ChevronDown
          className={`w-4 h-4 text-[var(--studio-muted)] shrink-0 transition-transform duration-200 ${
            open ? "rotate-180" : ""
          }`}
          strokeWidth={1.75}
        />
      </button>
      {open && (
        <div className="px-4 pb-4 pt-3 border-t border-[var(--studio-border)] bg-[var(--studio-surface)]">
          {children}
        </div>
      )}
    </div>
  );
}
