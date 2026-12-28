export interface LangBadgeProps {
  lang: "vi" | "en" | string;
  suffix?: string;
  variant?: "soft" | "solid" | "overlay" | "neutral";
  className?: string;
}

export function LangBadge({
  lang,
  suffix,
  variant = "soft",
  className = "",
}: LangBadgeProps) {
  const code = (lang || "").toLowerCase() === "en" ? "EN" : "VI";
  const styles = {
    soft:
      code === "VI"
        ? "bg-[#EEF2FF] text-[#4F46E5] border border-[#C7D2FE]"
        : "bg-[#E0F2FE] text-[#0369A1] border border-[#BAE6FD]",
    solid:
      code === "VI"
        ? "bg-[#4F46E5] text-white border border-[#4F46E5]"
        : "bg-[#0369A1] text-white border border-[#0369A1]",
    overlay:
      "bg-white/95 text-[#0F172A] border border-white/80 backdrop-blur-xs shadow-xs",
    neutral: "bg-[#F1F5F9] text-[#475569] border border-[#E2E8F0]",
  }[variant];

  return (
    <span
      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[11px] font-semibold leading-tight whitespace-nowrap ${styles} ${className}`}
    >
      <span className="font-bold tracking-wide">{code}</span>
      {suffix && (
        <>
          <span className="opacity-50">•</span>
          <span className="font-medium">{suffix}</span>
        </>
      )}
    </span>
  );
}
