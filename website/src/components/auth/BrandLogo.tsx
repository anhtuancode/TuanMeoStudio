import Link from "next/link";

export function BrandLogo({ href = "/" }: { href?: string }) {
  return (
    <Link
      href={href}
      className="inline-flex items-center gap-2.5 rounded-xl focus-visible:outline-2 focus-visible:outline-[#FF6B2C] focus-visible:outline-offset-4 group shrink-0"
      aria-label="CatClip AI — Trang chủ"
    >
      {/* Clean dark glass frame — zero white box around /images/logo-mark.png */}
      <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-[#FF6B2C]/25 bg-[#1A2030] p-1.5 shadow-[0_8px_20px_rgba(0,0,0,0.4)] transition-colors group-hover:border-[#FF6B2C]/50">
        <img
          src="/images/logo-mark.png"
          alt="Logo CatClip AI"
          className="h-full w-full object-contain"
        />
      </span>
      <span className="font-headline text-[1.125rem] font-extrabold tracking-tight text-white">
        Cat<span className="text-[#FF6B2C]">Clip</span>
      </span>
      <span className="rounded-md border border-[#263044] bg-[#141925] px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-[#94A3B8]">
        AI
      </span>
    </Link>
  );
}
