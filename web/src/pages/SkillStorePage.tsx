import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, Lock, Search, Sparkles, Zap } from "lucide-react";
import catalogData from "../generated/shared/skills.catalog.json";
import type { SkillCatalogItem, SkillCategory } from "../generated/shared/contract";

const STORE_SKILLS = catalogData.skills as SkillCatalogItem[];

const FILTERS: { id: SkillCategory; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "shorts", label: "Shorts 9:16" },
  { id: "long", label: "Video dài 16:9" },
  { id: "2d", label: "Hoạt hình 2D" },
  { id: "3d", label: "3D Mô phỏng" },
  { id: "history", label: "Kể chuyện lịch sử" },
];

export default function SkillStorePage() {
  const [query, setQuery] = useState("");
  const [cat, setCat] = useState<SkillCategory>("all");
  const [onlyOwned, setOnlyOwned] = useState(false);

  const ownedCount = STORE_SKILLS.filter((s) => s.ownedBuiltin).length;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return STORE_SKILLS.filter((s) => {
      if (onlyOwned && !s.ownedBuiltin) return false;
      if (cat !== "all" && !s.categories.includes(cat)) return false;
      if (q && !`${s.name} ${s.description} ${s.format}`.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [query, cat, onlyOwned]);

  return (
    <div className="space-y-5">
      {/* Header */}
      <header className="space-y-1">
        <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
          Cửa hàng Skill tạo video
        </h1>
        <p className="text-[13.5px] text-[var(--studio-muted)]">
          Mỗi Skill là một quy trình khép kín từ kịch bản, giọng đọc, hình ảnh đến xuất video hoàn chỉnh
        </p>
      </header>

      {/* Search + Owned Filter */}
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[240px] max-w-md">
          <Search className="w-4 h-4 text-[var(--studio-muted)] absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tìm kiếm Skill..."
            className="studio-input w-full pl-10 pr-3.5 py-2 text-[13.5px]"
          />
        </div>

        <button
          type="button"
          onClick={() => setOnlyOwned((v) => !v)}
          className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-[13px] font-semibold border transition-colors cursor-pointer ${
            onlyOwned
              ? "bg-[var(--studio-success-soft)] border-[var(--studio-success)]/40 text-[var(--studio-success)]"
              : "bg-[var(--studio-surface)] border-[var(--studio-border)] text-[var(--studio-text)] hover:bg-[var(--studio-surface-2)]"
          }`}
        >
          <CheckCircle2 className="w-4 h-4 text-[var(--studio-success)]" />
          Skill đã sở hữu ({ownedCount})
        </button>
      </div>

      {/* Category Pills */}
      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((f) => {
          const active = cat === f.id;
          return (
            <button
              key={f.id}
              type="button"
              onClick={() => setCat(f.id)}
              className={`px-3.5 py-1.5 rounded-full text-[13px] font-medium transition-colors cursor-pointer ${
                active
                  ? "bg-[var(--studio-accent)] text-white font-semibold shadow-sm"
                  : "bg-[var(--studio-surface)] border border-[var(--studio-border)] text-[var(--studio-muted)] hover:text-[var(--studio-title)]"
              }`}
            >
              {f.label}
            </button>
          );
        })}
      </div>

      {/* 3-Column Skill Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {filtered.map((skill) => (
          <article
            key={skill.id}
            className="studio-card overflow-hidden flex flex-col hover:border-[var(--studio-accent-border)] transition-colors"
          >
            {/* Preview Cover */}
            <div className="relative aspect-[16/9] bg-[var(--studio-surface-2)] overflow-hidden group">
              <img
                src={skill.thumbStudio}
                alt={skill.name}
                className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/50 via-transparent to-black/25" />
              <span className="absolute top-2.5 left-2.5 px-2.5 py-0.5 rounded-md bg-black/65 backdrop-blur-xs text-white text-[11px] font-semibold">
                {skill.format}
              </span>
              {skill.ownedBuiltin ? (
                <span className="absolute top-2.5 right-2.5 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-white/95 text-[#059669] text-[11px] font-semibold shadow-xs">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#10B981]" />
                  Đã sở hữu
                </span>
              ) : (
                <span className="absolute top-2.5 right-2.5 inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[var(--studio-accent)] text-white text-[11px] font-semibold shadow-xs">
                  <Sparkles className="w-3 h-3" />
                  {skill.badge || "Gói mở rộng"}
                </span>
              )}
            </div>

            {/* Body */}
            <div className="p-4 flex-1 flex flex-col justify-between gap-3.5">
              <div className="space-y-2.5">
                <h2 className="text-[15.5px] font-bold text-[var(--studio-title)] leading-snug">
                  {skill.name}
                </h2>
                <p className="text-[12.5px] text-[var(--studio-muted)] leading-relaxed line-clamp-2">
                  {skill.description}
                </p>

                {/* Pipeline Strip */}
                <div className="flex flex-wrap items-center gap-1 px-2.5 py-1.5 rounded-lg bg-[var(--studio-surface-2)] border border-[var(--studio-border)] text-[11.5px] font-medium text-[var(--studio-text)]">
                  {skill.steps.map((st, idx) => (
                    <span key={st} className="inline-flex items-center gap-1">
                      <span className={idx === skill.steps.length - 1 ? "text-[var(--studio-accent)] font-semibold" : ""}>
                        {st}
                      </span>
                      {idx < skill.steps.length - 1 && (
                        <span className="text-[var(--studio-muted)]">→</span>
                      )}
                    </span>
                  ))}
                </div>

                <div className="flex items-center gap-1.5 text-[12px] text-[var(--studio-muted)]">
                  <Zap className="w-3.5 h-3.5 text-[var(--studio-accent)] shrink-0" />
                  <span>{skill.costNote}</span>
                </div>
              </div>

              {/* Action Footer */}
              <div className="pt-1 flex items-center gap-2">
                {skill.ownedBuiltin && skill.studioRoute ? (
                  <>
                    <Link
                      to={skill.studioRoute}
                      className="flex-1 inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl border border-[var(--studio-accent-border)] bg-[var(--studio-accent-soft)]/50 text-[var(--studio-accent)] hover:bg-[var(--studio-accent)] hover:text-white text-[13px] font-semibold transition-colors"
                    >
                      Dùng Skill này
                      <ArrowRight className="w-3.5 h-3.5" />
                    </Link>
                    {skill.libraryRoute && (
                      <Link
                        to={skill.libraryRoute}
                        className="studio-btn-secondary px-3 py-2 rounded-xl text-[12.5px] font-medium"
                      >
                        Kho
                      </Link>
                    )}
                  </>
                ) : (
                  <button
                    type="button"
                    disabled
                    className="w-full inline-flex items-center justify-center gap-1.5 px-3.5 py-2 rounded-xl bg-[var(--studio-surface-2)] border border-[var(--studio-border)] text-[var(--studio-muted)] text-[13px] font-semibold cursor-not-allowed"
                  >
                    <Lock className="w-3.5 h-3.5" />
                    Sắp ra mắt
                  </button>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
