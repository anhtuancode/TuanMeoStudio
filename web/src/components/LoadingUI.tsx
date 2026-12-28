import type { ButtonHTMLAttributes, ReactNode } from "react";
import { useIsFetching } from "@tanstack/react-query";
import { Loader2 } from "lucide-react";

export function TopProgressBar() {
  const fetching = useIsFetching();
  if (fetching <= 0) return null;

  return (
    <div
      className="fixed top-0 left-0 right-0 z-50 h-[2.5px] bg-[var(--studio-accent-soft)] overflow-hidden pointer-events-none"
      aria-hidden="true"
    >
      <div className="h-full w-1/3 bg-[var(--studio-accent)] rounded-full animate-[indeterminate_1.1s_ease-in-out_infinite]" />
    </div>
  );
}

export interface LoadingButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  loading?: boolean;
  loadingText?: string;
  icon?: ReactNode;
  variant?: "primary" | "secondary" | "soft" | "danger" | "ghost";
  size?: "sm" | "md";
}

export function LoadingButton({
  loading = false,
  loadingText,
  icon,
  variant = "primary",
  size = "md",
  disabled,
  className = "",
  children,
  type = "button",
  ...rest
}: LoadingButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-1.5 font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed whitespace-nowrap cursor-pointer";
  const sizes = {
    sm: "px-3.5 py-2 rounded-xl text-[13px]",
    md: "px-4 py-2.5 rounded-xl text-[13.5px]",
  };
  const variants = {
    primary: "studio-btn-primary",
    secondary: "studio-btn-secondary",
    soft: "bg-[var(--studio-accent-soft)] hover:brightness-110 border border-[var(--studio-accent-border)] text-[var(--studio-accent)]",
    danger: "bg-[var(--studio-danger-soft)] hover:brightness-110 border border-[var(--studio-danger)]/35 text-[var(--studio-danger)]",
    ghost: "bg-transparent hover:bg-[var(--studio-surface-2)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]",
  };

  return (
    <button
      type={type}
      disabled={Boolean(disabled || loading)}
      aria-busy={loading || undefined}
      className={`${base} ${sizes[size]} ${variants[variant]} ${className}`}
      {...rest}
    >
      {loading ? (
        <Loader2 className="w-3.5 h-3.5 motion-safe:animate-spin shrink-0" strokeWidth={2} />
      ) : (
        icon
      )}
      <span>{loading && loadingText ? loadingText : children}</span>
    </button>
  );
}

export function SkeletonCard({ compact = false }: { compact?: boolean }) {
  return (
    <div className="rounded-2xl border border-[var(--studio-border)] bg-[var(--studio-surface)] overflow-hidden motion-safe:animate-pulse">
      {!compact && <div className="aspect-[16/10] bg-[var(--studio-surface-2)]" />}
      <div className="p-4 space-y-3">
        <div className="h-4 w-3/4 rounded-lg bg-[var(--studio-surface-2)]" />
        <div className="h-3 w-1/2 rounded-lg bg-[var(--studio-surface-2)]/70" />
        <div className="h-2 w-full rounded-full bg-[var(--studio-surface-2)]/60" />
      </div>
    </div>
  );
}

export function PageSkeleton({
  variant = "grid",
  count = 6,
}: {
  variant?: "grid" | "list" | "detail";
  count?: number;
}) {
  if (variant === "list") {
    return (
      <div className="space-y-3" aria-label="Đang tải dữ liệu">
        {Array.from({ length: count }).map((_, i) => (
          <SkeletonCard key={i} compact />
        ))}
      </div>
    );
  }

  if (variant === "detail") {
    return (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6" aria-label="Đang tải chi tiết">
        <div className="lg:col-span-8 space-y-4">
          <SkeletonCard compact />
          <SkeletonCard compact />
          <SkeletonCard compact />
        </div>
        <div className="lg:col-span-4 space-y-4">
          <SkeletonCard />
          <SkeletonCard compact />
        </div>
      </div>
    );
  }

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5" aria-label="Đang tải danh sách">
      {Array.from({ length: count }).map((_, i) => (
        <SkeletonCard key={i} />
      ))}
    </div>
  );
}
