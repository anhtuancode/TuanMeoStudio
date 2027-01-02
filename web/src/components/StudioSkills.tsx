import { Link, useLocation } from "react-router-dom";
import { BookOpen, Box, Clapperboard, Tent } from "lucide-react";
import catalogData from "../generated/shared/skills.catalog.json";
import type { SkillCatalogItem } from "../generated/shared/contract";

export const ownedSkills = (catalogData.skills as SkillCatalogItem[]).filter(
  (s) => s.ownedBuiltin && Boolean(s.studioRoute)
);

export const skills = [
  {
    id: "shorts",
    name: "Shorts",
    format: "9:16 · 30–60 giây · 0đ",
    badge: "Phổ biến",
    thumb: "/style-thumbs/stickman_2d_on_3d.jpg?v=2",
    gradient: "from-[#171F32] via-[#121724] to-[#2B1912]",
    create: "/new",
    library: "/library",
    icon: Clapperboard,
  },
  {
    id: "survival",
    name: "Người Que Sinh Tồn",
    format: "16:9 · 10–15 phút · 0đ",
    thumb: "/style-thumbs/survival.jpg",
    gradient: "from-[#0E1A30] via-[#142544] to-[#0B1220]",
    create: "/new?skill=survival",
    library: "/library/survival",
    icon: Tent,
  },
  {
    id: "history",
    name: "Miêu Sử Quán",
    format: "16:9 · 20–30 phút · 0đ",
    thumb: "/style-thumbs/mieu-su-quan.jpg",
    gradient: "from-[#221A26] via-[#2C242E] to-[#141720]",
    create: "/history",
    library: "/library/history",
    icon: BookOpen,
  },
];

const libraryTabs = [
  { id: "shorts", name: "2D Shorts", to: "/library", icon: Clapperboard },
  { id: "survival", name: "2D Sinh tồn", to: "/library/survival", icon: Tent },
  { id: "history", name: "2D Miêu Sử Quán", to: "/library/history", icon: BookOpen },
  { id: "3d", name: "Sân khấu 3D", to: "/library/3d", icon: Box },
];

export function SkillPicker({
  active,
  survival = true,
  locked = false,
}: {
  active: string;
  survival?: boolean;
  locked?: boolean;
}) {
  return (
    <nav aria-label="Chọn skill" className="grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-[780px]">
      {skills
        .filter((s) => survival || s.id !== "survival")
        .map((s) => {
          const Icon = s.icon;
          const selected = s.id === active;
          const cls = `group relative rounded-2xl overflow-hidden border-2 transition-all bg-[var(--studio-surface)] text-left ${
            selected
              ? "border-[var(--studio-accent)] shadow-[var(--studio-accent-glow)]"
              : "border-[var(--studio-border)] hover:border-[var(--studio-border-strong)]"
          }${locked && !selected ? " opacity-50 pointer-events-none" : ""}`;
          const inner = (
            <div className={`relative aspect-[16/10] w-full overflow-hidden bg-gradient-to-br ${s.gradient}`}>
              <img
                src={s.thumb}
                alt=""
                className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-300"
              />
              <div className="absolute inset-x-0 bottom-0 h-20 bg-gradient-to-t from-black/90 via-black/50 to-transparent" />
              {selected ? (
                <span className="absolute top-2 left-2 px-2.5 py-0.5 rounded-full bg-[var(--studio-accent)] text-white text-[10.5px] font-semibold shadow">
                  Đang chọn
                </span>
              ) : s.badge ? (
                <span className="absolute top-2 left-2 px-2.5 py-0.5 rounded-full bg-black/55 backdrop-blur-sm border border-white/20 text-white text-[10.5px] font-medium">
                  {s.badge}
                </span>
              ) : null}
              <div className="absolute inset-x-0 bottom-0 p-2.5 flex items-end justify-between gap-2">
                <div className="min-w-0">
                  <div className="flex items-center gap-1.5 text-[13.5px] font-semibold text-white leading-tight truncate">
                    <Icon className="w-3.5 h-3.5 shrink-0 opacity-90" strokeWidth={2} />
                    <span className="truncate">{s.name}</span>
                  </div>
                  <div
                    className="text-[11.5px] font-medium mt-0.5 truncate"
                    style={{ color: selected ? "#FF9E75" : "#CBD5E1" }}
                  >
                    {s.format}
                  </div>
                </div>
              </div>
            </div>
          );
          return selected || locked ? (
            <span
              key={s.id}
              aria-current={selected ? "page" : undefined}
              aria-disabled={locked}
              className={cls}
            >
              {inner}
            </span>
          ) : (
            <Link className={cls} key={s.id} to={s.create} aria-label={s.name}>
              {inner}
            </Link>
          );
        })}
    </nav>
  );
}

export function SkillOverview() {
  return (
    <section className="grid gap-3 md:grid-cols-3" aria-label="Skill sản xuất">
      {skills.map(({ id, name, format, icon: Icon, create, library }) => (
        <div
          key={id}
          className="studio-card p-4 flex flex-col justify-between gap-3.5 hover:border-[var(--studio-accent-border)] transition-colors"
        >
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl grid place-items-center bg-[var(--studio-accent-soft)] text-[var(--studio-accent)] shrink-0">
              <Icon className="w-5 h-5" strokeWidth={1.9} />
            </div>
            <div className="min-w-0">
              <h2 className="font-bold text-[15px] text-[var(--studio-title)] truncate">{name}</h2>
              <p className="text-xs text-[var(--studio-muted)] mt-0.5">{format}</p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-sm">
            <Link
              className="studio-btn-secondary flex-1 text-center rounded-xl px-3 py-2 font-medium text-[13px]"
              to={create}
            >
              Tạo video
            </Link>
            <Link
              className="rounded-xl px-3 py-2 text-[13px] font-medium text-[var(--studio-muted)] hover:text-[var(--studio-title)] hover:bg-[var(--studio-surface-2)] transition-colors"
              to={library}
            >
              Kho 2D
            </Link>
          </div>
        </div>
      ))}
    </section>
  );
}

export function LibraryHeader({ standalone = false }: { standalone?: boolean }) {
  const { pathname } = useLocation();
  const is3d = pathname === "/library/3d";
  const skill = skills.find((s) => s.library === pathname) ?? skills[0];
  const activeTab = is3d ? "3d" : skill.id;
  return (
    <header className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-[24px] font-bold tracking-tight text-[var(--studio-title)]">
            {is3d?"Kho tài nguyên 3D":`Kho 2D · ${skill.name}`}
          </h1>
          <p className="text-[13.5px] text-[var(--studio-muted)] mt-1">
            {is3d?"Sân khấu, nhân vật và đạo cụ 3D":skill.id==="history"?"Bối cảnh cổ trang, nhân vật và minh họa":skill.id==="survival"?"Bối cảnh dùng riêng cho phim sinh tồn":"Nền, biểu cảm, nhân vật và đạo cụ người que"}
          </p>
        </div>
        <Link
          to={is3d ? "/new" : skill.create}
          className="studio-btn-primary rounded-xl px-4 py-2.5 text-[13.5px] font-semibold"
        >
          {is3d ? "Tạo video mới" : `Tạo video ${skill.name}`}
        </Link>
      </div>
      {!standalone && (
        <nav aria-label="Chọn kho tài nguyên" className="studio-segmented">
          {libraryTabs.map((t) => {
            const Icon = t.icon;
            const selected = t.id === activeTab;
            return selected ? (
              <span key={t.id} aria-current="page" className="studio-seg-item studio-seg-active">
                <Icon className="w-4 h-4 shrink-0" strokeWidth={1.9} />
                <span>{t.name}</span>
              </span>
            ) : (
              <Link key={t.id} to={t.to} className="studio-seg-item">
                <Icon className="w-4 h-4 shrink-0" strokeWidth={1.8} />
                <span>{t.name}</span>
              </Link>
            );
          })}
        </nav>
      )}
    </header>
  );
}
