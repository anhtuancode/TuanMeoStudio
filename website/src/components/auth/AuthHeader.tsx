import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { BrandLogo } from "./BrandLogo";

export function AuthHeader({ showLoginButton = false }: { showLoginButton?: boolean }) {
  return (
    <header className="pointer-events-none fixed inset-x-0 top-0 z-30 h-16 w-full max-w-full px-4 sm:h-20 sm:px-6 lg:px-10">
      <div className="flex h-full w-full items-center justify-between gap-2 sm:gap-4">
        <div className="pointer-events-auto">
          <BrandLogo href="/" />
        </div>
        <nav aria-label="Điều hướng tài khoản" className="pointer-events-auto flex items-center gap-2 sm:gap-3">
          <Link
            href="/"
            aria-label="Về trang chủ"
            className={
              showLoginButton
                ? "inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-transparent px-2.5 text-xs font-medium text-[#94A3B8] transition-colors hover:border-[#232C3F] hover:bg-[#141925]/85 hover:text-white sm:min-h-[38px] sm:px-3.5"
                : "inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-[#232C3F] bg-[#141925]/85 px-3.5 text-xs font-medium text-[#CBD5E1] backdrop-blur-md transition-colors hover:border-[#33415C] hover:bg-[#1C2333] hover:text-white sm:min-h-[38px] sm:px-4"
            }
          >
            <ArrowLeft className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className={`whitespace-nowrap ${showLoginButton ? "hidden sm:inline" : ""}`}>
              Về trang chủ
            </span>
          </Link>
          {showLoginButton && (
            <Link
              href="/login"
              className="inline-flex min-h-[36px] items-center whitespace-nowrap rounded-full border border-[#232C3F] bg-[#141925]/90 px-4 text-xs font-semibold text-white backdrop-blur-md transition-colors hover:border-[#FF6B2C]/50 hover:bg-[#1C2333] sm:min-h-[38px]"
            >
              Đăng nhập
            </Link>
          )}
        </nav>
      </div>
    </header>
  );
}
