"use client";

import { useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Cpu, ExternalLink, Play, X, Zap } from "lucide-react";

import catalogData from "../../generated/shared/skills.catalog.json";
import {
  STUDIO_LOCAL_PORTS,
  type SkillCatalogItem,
  type SkillCategory,
} from "../../generated/shared/contract";

const FILTERS: { id: SkillCategory; label: string }[] = [
  { id: "all", label: "Tất cả" },
  { id: "shorts", label: "Shorts 9:16" },
  { id: "long", label: "Video dài 16:9" },
  { id: "2d", label: "Hoạt hình 2D" },
  { id: "3d", label: "3D Mô phỏng" },
  { id: "history", label: "Kể chuyện lịch sử" },
];

const SKILLS = catalogData.skills as SkillCatalogItem[];

async function probeLocalStudio(): Promise<string | null> {
  for (const port of STUDIO_LOCAL_PORTS) {
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => ctrl.abort(), 500);
    try {
      const res = await fetch(`http://127.0.0.1:${port}/api/health`, {
        signal: ctrl.signal,
        credentials: "omit",
      });
      if (res.ok) {
        const data = (await res.json()) as { ok?: boolean; app?: string };
        if (data.ok && (!data.app || data.app === "tuanmeostudio")) {
          return `http://127.0.0.1:${port}`;
        }
      }
    } catch {
      // Studio not running on this port or blocked by browser PNA/Shields
    } finally {
      window.clearTimeout(timer);
    }
  }
  return null;
}

export function SkillCatalogSection() {
  const [activeFilter, setActiveFilter] = useState<SkillCategory>("all");
  const [selectedSkill, setSelectedSkill] = useState<SkillCatalogItem | null>(null);
  const [studioOrigin, setStudioOrigin] = useState<string | null>(null);
  const [probing, setProbing] = useState(false);
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  const visibleSkills =
    activeFilter === "all"
      ? SKILLS
      : SKILLS.filter((s) => s.categories.includes(activeFilter));

  async function openSkillModal(skill: SkillCatalogItem) {
    setSelectedSkill(skill);
    setStudioOrigin(null);
    dialogRef.current?.showModal();
    if (!skill.ownedBuiltin) return;
    setProbing(true);
    const origin = await probeLocalStudio();
    setStudioOrigin(origin);
    setProbing(false);
  }

  return (
    <section id="kho-skill" className="mx-auto max-w-[1200px] px-6 py-20 lg:px-8">
      {/* Header + Filter Pills */}
      <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
        <div className="max-w-lg">
          <h2 className="font-headline text-3xl font-extrabold leading-tight tracking-tight text-white sm:text-[2.25rem]">
            Kho Skill Ngách — Chọn phong cách, ra video ngay
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-[#94A3B8]">
            Mỗi Skill là một gói thiết lập hoàn chỉnh gồm bối cảnh, nhân vật, nhịp chuyển cảnh và âm thanh chuẩn ngách triệu view.
          </p>
        </div>

        <div className="flex max-w-[520px] flex-wrap gap-2 lg:justify-end" role="tablist" aria-label="Lọc Kho Skill">
          {FILTERS.map((f) => {
            const active = activeFilter === f.id;
            return (
              <button
                key={f.id}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => setActiveFilter(f.id)}
                className={`inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                  active
                    ? "bg-[#FF6B2C] text-white shadow-[0_4px_16px_rgba(255,107,44,0.3)]"
                    : "border border-[#232C3F] bg-[#141925] text-[#CBD5E1] hover:border-[#33415C] hover:text-white"
                }`}
              >
                <span>{f.label}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* 3x2 Skill Grid */}
      <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
        {visibleSkills.map((skill) => (
          <article
            key={skill.id}
            className="flex flex-col overflow-hidden rounded-2xl border border-[#232C3F] bg-[#141925] transition-colors hover:border-[#33415C]"
          >
            <div className="relative overflow-hidden border-b border-[#232C3F] bg-[#0B0E14]">
              <img
                src={skill.thumbWebsite}
                alt={skill.name}
                className="aspect-[16/10] w-full object-cover"
              />
              {skill.badge && (
                <span
                  className={`absolute left-3 top-3 rounded-md px-2 py-0.5 text-[10px] font-bold tracking-wide shadow ${
                    skill.ownedBuiltin
                      ? "bg-[#10B981] text-white"
                      : "bg-[#0B0E14]/90 text-[#FACC15] border border-[#FACC15]/30"
                  }`}
                >
                  {skill.badge}
                </span>
              )}
              <button
                type="button"
                onClick={() => void openSkillModal(skill)}
                aria-label={`Mở ${skill.name}`}
                className="absolute bottom-2.5 right-2.5 flex h-8 w-8 cursor-pointer items-center justify-center rounded-full border border-white/25 bg-black/75 text-white transition-transform hover:scale-105 hover:bg-[#FF6B2C]"
              >
                <Play className="ml-0.5 h-3.5 w-3.5 fill-current" aria-hidden="true" />
              </button>
            </div>

            <div className="flex flex-1 flex-col p-5">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <span className="font-medium text-[#94A3B8]">{skill.format} · {skill.durationLabel}</span>
                {skill.hardwareKind === "cpu" ? (
                  <span className="inline-flex items-center gap-1 rounded-md border border-[#10B981]/30 bg-[#10B981]/12 px-2 py-0.5 font-semibold text-[#34D399]">
                    <Zap className="h-3 w-3" aria-hidden="true" />
                    {skill.hardwareLabel}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 rounded-md border border-[#6366F1]/30 bg-[#6366F1]/14 px-2 py-0.5 font-semibold text-[#A5B4FC]">
                    <Cpu className="h-3 w-3" aria-hidden="true" />
                    {skill.hardwareLabel}
                  </span>
                )}
              </div>

              <h3 className="mt-3 font-headline text-[1.05rem] font-bold text-white">
                {skill.name}
              </h3>
              <p className="mt-1.5 flex-1 text-[0.8125rem] leading-relaxed text-[#94A3B8]">
                {skill.description}
              </p>

              <p className="mt-3 text-[11px] font-medium text-[#34D399]">
                {skill.costNote}
              </p>

              <div className="mt-4">
                <button
                  type="button"
                  onClick={() => void openSkillModal(skill)}
                  className={`inline-flex min-h-[42px] w-full cursor-pointer items-center justify-center gap-1.5 rounded-xl px-4 text-xs font-semibold transition-colors ${
                    skill.ownedBuiltin
                      ? "bg-[#FF6B2C] text-white shadow-[0_6px_20px_rgba(255,107,44,0.28)] hover:bg-[#FF8049]"
                      : "border border-[#232C3F] bg-[#1C2333] text-white hover:border-[#33415C] hover:bg-[#242D42]"
                  }`}
                >
                  <span>{skill.ownedBuiltin ? "Dùng Skill này" : "Xem lộ trình mở khóa"}</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            </div>
          </article>
        ))}
      </div>

      {/* Bottom Free Starter Banner */}
      <div className="mt-8 flex flex-col items-start justify-between gap-5 rounded-2xl border border-[#10B981]/30 bg-gradient-to-r from-[#0E1E1D] via-[#141925] to-[#141925] p-5 sm:flex-row sm:items-center sm:px-7">
        <div className="flex items-center gap-4">
          <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-white p-1 ring-2 ring-[#10B981]/40">
            <img
              src="/images/mascot.png"
              alt="Mascot CatClip AI"
              className="h-full w-full rounded-full object-contain"
            />
          </span>
          <div>
            <p className="text-[11px] font-semibold text-[#34D399]">
              Trải nghiệm thực tế trước khi quyết định
            </p>
            <h3 className="mt-0.5 font-headline text-base font-bold text-white">
              Tải ngay Skill &ldquo;Mẹo Hay Mỗi Ngày&rdquo; hoàn toàn miễn phí
            </h3>
            <p className="mt-0.5 text-xs text-[#94A3B8]">
              Chạy thử ngay trên máy của bạn với hướng dẫn từng bước bằng tiếng Việt, xuất video đầu tiên trong 2 phút.
            </p>
          </div>
        </div>

        <Link
          href="/register"
          className="inline-flex min-h-[44px] shrink-0 items-center gap-1.5 rounded-xl bg-[#FF6B2C] px-5 text-xs font-semibold text-white shadow-[0_6px_20px_rgba(255,107,44,0.28)] transition-colors hover:bg-[#FF8049]"
        >
          <span>Nhận Skill Miễn Phí</span>
          <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
        </Link>
      </div>

      {/* Native demo dialog */}
      <dialog
        ref={dialogRef}
        className="demo-dialog"
        aria-labelledby="skill-demo-title"
        onClick={(e) => {
          if (e.target === dialogRef.current) dialogRef.current?.close();
        }}
      >
        {selectedSkill && (
          <div className="p-6">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="text-xs font-semibold text-[#34D399]">
                  {selectedSkill.format} · {selectedSkill.durationLabel}
                </span>
                <h3 id="skill-demo-title" className="mt-1 font-headline text-lg font-bold text-white">
                  {selectedSkill.name}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => dialogRef.current?.close()}
                aria-label="Đóng"
                className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-[#232C3F] text-[#94A3B8] hover:text-white"
              >
                <X className="h-4 w-4" aria-hidden="true" />
              </button>
            </div>
            <img
              src={selectedSkill.thumbWebsite}
              alt={selectedSkill.name}
              className="mt-4 aspect-video w-full rounded-xl border border-[#263044] object-cover"
            />
            <p className="mt-3 text-sm leading-relaxed text-[#CBD5E1]">{selectedSkill.description}</p>
            <div className="mt-4 rounded-xl border border-[#232C3F] bg-[#0E121B] p-3 text-xs text-[#94A3B8]">
              {!selectedSkill.ownedBuiltin ? (
                <span>Gói Skill mở rộng đang hoàn thiện. Đăng ký tài khoản để nhận thông báo sớm.</span>
              ) : probing ? (
                <span>Đang kiểm tra Tuấn Mèo Studio trên máy của bạn…</span>
              ) : studioOrigin ? (
                <span className="font-semibold text-[#34D399]">
                  ✓ Đã phát hiện Tuấn Mèo Studio đang chạy tại {studioOrigin}
                </span>
              ) : (
                <span>
                  Chưa thấy Studio chạy trên máy (hoặc trình duyệt đang chặn kết nối nội bộ). Bạn có thể mở nếu đã bật Studio, hoặc tải bản cài đặt 0đ.
                </span>
              )}
            </div>
            <div className="mt-5 flex flex-wrap justify-end gap-2.5">
              <button
                type="button"
                onClick={() => dialogRef.current?.close()}
                className="min-h-[40px] cursor-pointer rounded-xl border border-[#232C3F] px-4 text-xs font-semibold text-[#CBD5E1] hover:bg-[#1C2333]"
              >
                Đóng
              </button>
              {selectedSkill.ownedBuiltin && (
                <a
                  href={`${studioOrigin || "http://127.0.0.1:8000"}${selectedSkill.studioRoute}`}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={`inline-flex min-h-[40px] items-center gap-1.5 rounded-xl px-4 text-xs font-semibold transition-colors ${
                    studioOrigin
                      ? "bg-[#FF6B2C] text-white hover:bg-[#FF8049]"
                      : "border border-[#FF6B2C]/40 bg-[#FF6B2C]/15 text-[#FF8049] hover:bg-[#FF6B2C] hover:text-white"
                  }`}
                >
                  <span>{studioOrigin ? "Mở ngay trong Studio" : "Đã bật Studio? Mở sang tab mới"}</span>
                  <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                </a>
              )}
              <Link
                href="/register"
                className="inline-flex min-h-[40px] items-center gap-1.5 rounded-xl bg-[#10B981] px-4 text-xs font-semibold text-white hover:bg-[#059669]"
              >
                <span>Chưa cài? Tải bản 0đ</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </div>
          </div>
        )}
      </dialog>
    </section>
  );
}
