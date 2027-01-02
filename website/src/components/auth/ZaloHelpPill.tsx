const ZALO_URL = process.env.NEXT_PUBLIC_ZALO_SUPPORT_URL || "https://zalo.me";

/**
 * Splits prompt text around the first "Nhắn Zalo" segment so the CTA renders
 * in signature orange #FF6B2C without breaking callers passing full copy.
 */
function renderZaloCopy(text: string) {
  const marker = "Nhắn Zalo";
  const idx = text.indexOf(marker);
  if (idx === -1) {
    return (
      <span className="font-semibold text-[#FF6B2C] group-hover:underline">
        {text}
      </span>
    );
  }
  const before = text.slice(0, idx);
  const after = text.slice(idx);
  return (
    <>
      <span className="text-[#CBD5E1]">{before}</span>
      <span className="font-semibold text-[#FF6B2C] transition-colors group-hover:text-[#FF8049] group-hover:underline">
        {after}
      </span>
    </>
  );
}

export function ZaloHelpPill({
  text,
  className = "",
}: {
  text: string;
  className?: string;
}) {
  return (
    <a
      href={ZALO_URL}
      target="_blank"
      rel="noopener noreferrer"
      className={`group inline-flex items-center gap-2.5 rounded-full border border-[#232C3F] bg-[#141925]/90 py-1.5 pl-1.5 pr-4 text-xs shadow-[0_12px_36px_rgba(0,0,0,0.45)] backdrop-blur-md transition-colors hover:border-[#FF6B2C]/45 ${className}`}
    >
      <span className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white p-0.5 ring-1 ring-[#263044]">
        <img
          src="/images/mascot.png"
          alt="Hỗ trợ viên CatClip"
          className="h-full w-full rounded-full object-contain"
        />
        <span
          aria-hidden="true"
          className="absolute bottom-0 right-0 h-2.5 w-2.5 rounded-full bg-[#10B981] ring-2 ring-[#141925]"
        />
      </span>
      <span className="leading-snug">{renderZaloCopy(text)}</span>
    </a>
  );
}
