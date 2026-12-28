export type BadgeTone = "success" | "info" | "warning" | "danger" | "neutral";

const TONE_MAP: Record<BadgeTone, { wrap: string; dot: string }> = {
  success: {
    wrap: "bg-[var(--studio-success-soft)] text-[var(--studio-success)] border border-[var(--studio-success)]/25",
    dot: "bg-[var(--studio-success)]",
  },
  info: {
    wrap: "bg-[var(--studio-info-soft)] text-[var(--studio-info)] border border-[var(--studio-info)]/25",
    dot: "bg-[var(--studio-info)]",
  },
  warning: {
    wrap: "bg-[var(--studio-warning-soft)] text-[var(--studio-warning)] border border-[var(--studio-warning)]/25",
    dot: "bg-[var(--studio-warning)]",
  },
  danger: {
    wrap: "bg-[var(--studio-danger-soft)] text-[var(--studio-danger)] border border-[var(--studio-danger)]/25",
    dot: "bg-[var(--studio-danger)]",
  },
  neutral: {
    wrap: "bg-[var(--studio-surface-2)] text-[var(--studio-muted)] border border-[var(--studio-border)]",
    dot: "bg-[var(--studio-muted)]",
  },
};

export function StatusBadge({
  tone,
  label,
  dot = false,
  className = "",
}: {
  tone: BadgeTone;
  label: string;
  dot?: boolean;
  className?: string;
}) {
  const styles = TONE_MAP[tone];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-[12px] font-semibold leading-tight whitespace-nowrap ${styles.wrap} ${className}`}
    >
      {dot && <span className={`w-1.5 h-1.5 rounded-full shrink-0 ${styles.dot}`} aria-hidden="true" />}
      <span>{label}</span>
    </span>
  );
}
