import { AuthHeader } from "./AuthHeader";
import { ZaloHelpPill } from "./ZaloHelpPill";

export function AuthSplitShell({
  accent,
  zaloText,
  leftContent,
  rightContent,
  rightFooter,
  liveMessage,
  rightLabelledBy,
  leftLabel,
}: {
  accent: "warm" | "emerald";
  zaloText: string;
  leftContent: React.ReactNode;
  rightContent: React.ReactNode;
  rightFooter?: React.ReactNode;
  liveMessage?: string;
  rightLabelledBy: string;
  leftLabel: string;
}) {
  const leftBackdrop = accent === "emerald" ? "ambient-left-emerald" : "ambient-left-warm";

  return (
    <div className="relative min-h-dvh overflow-x-clip bg-[#0B0E14]">
      <AuthHeader />

      {/* Single polite live region for blur validation announcements */}
      <div aria-live="polite" className="visually-hidden">
        {liveMessage || ""}
      </div>

      <main className="grid min-h-dvh grid-cols-1 lg:grid-cols-2">
        {/* Left column — sticky full-viewport height on desktop, hidden on mobile (<1024px) */}
        <section
          aria-label={leftLabel}
          className={`${leftBackdrop} relative hidden flex-col items-center justify-center border-r border-[#232C3F]/60 px-10 pb-20 pt-20 lg:sticky lg:top-0 lg:flex lg:h-dvh xl:px-14`}
        >
          <div className="flex w-full max-w-[440px] flex-col items-center">
            {leftContent}
          </div>

          <div className="absolute bottom-6 left-7 xl:left-10">
            <ZaloHelpPill text={zaloText} />
          </div>
        </section>

        {/* Right column — centered Auth card with subtle top-right ambient glow */}
        <section
          aria-labelledby={rightLabelledBy}
          className="ambient-right-subtle flex min-h-dvh flex-col items-center justify-center px-4 pb-8 pt-20 sm:px-8 lg:min-h-0 lg:py-16"
        >
          <div className="flex w-full flex-col items-center">
            {rightContent}
            {rightFooter}
          </div>

          {/* Mobile-only Zalo support pill anchored cleanly at bottom */}
          <div className="mt-8 flex justify-center lg:hidden">
            <ZaloHelpPill text={zaloText} />
          </div>
        </section>
      </main>
    </div>
  );
}
