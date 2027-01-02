"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  CheckCircle2,
  Download,
  Gift,
  Laptop,
  LogOut,
  Sparkles,
  UserCheck,
  Video,
} from "lucide-react";
import { BrandLogo } from "@/components/auth/BrandLogo";
import { getSession, signOut, type AuthSession } from "@/lib/auth";

const STUDIO_DOWNLOAD_URL = process.env.NEXT_PUBLIC_STUDIO_DOWNLOAD_URL || "#download-studio";

export default function DashboardPage() {
  const router = useRouter();
  const [session, setSession] = useState<AuthSession | null>(null);
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    const current = getSession();
    if (!current) {
      router.replace("/login");
      return;
    }
    setSession(current);
    setChecked(true);
  }, [router]);

  async function handleSignOut() {
    await signOut();
    router.push("/login");
  }

  if (!checked || !session) {
    return (
      <div className="flex min-h-dvh items-center justify-center bg-[#0B0E14] text-sm text-[#94A3B8]">
        Đang kiểm tra phiên đăng nhập...
      </div>
    );
  }

  const { user, mode } = session;

  return (
    <div className="ambient-forgot-center min-h-dvh">
      <header className="border-b border-[#232C3F] bg-[#0B0E14]/90 backdrop-blur-md">
        <div className="mx-auto flex h-20 max-w-5xl items-center justify-between px-6 lg:px-8">
          <BrandLogo href="/" />
          <div className="flex items-center gap-3">
            <span className="hidden rounded-full border border-[#10B981]/30 bg-[#10B981]/12 px-3 py-1 text-xs font-semibold text-[#34D399] sm:inline-flex">
              Gói {user.plan} · Miễn phí
            </span>
            <button
              type="button"
              onClick={handleSignOut}
              className="inline-flex min-h-[38px] cursor-pointer items-center gap-1.5 rounded-xl border border-[#232C3F] bg-[#141925] px-3.5 text-xs font-semibold text-[#CBD5E1] transition-colors hover:border-[#EF4444]/40 hover:bg-[#EF4444]/10 hover:text-[#FCA5A5]"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Đăng xuất</span>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-5xl px-6 py-10 lg:px-8">
        <div className="auth-card p-6 sm:p-8">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/30 bg-[#10B981]/12 px-2.5 py-0.5 text-xs font-semibold text-[#34D399]">
                  <UserCheck className="h-3.5 w-3.5" aria-hidden="true" />
                  Đã xác thực tài khoản
                </span>
                {mode === "demo" && (
                  <span className="rounded-full border border-[#FACC15]/30 bg-[#FACC15]/10 px-2.5 py-0.5 text-[11px] font-medium text-[#FACC15]">
                    Chế độ Demo cục bộ
                  </span>
                )}
              </div>
              <h1 className="mt-3 font-headline text-2xl font-bold text-white">
                Xin chào, {user.fullName}
              </h1>
              <p className="mt-1 text-sm text-[#94A3B8]">
                {user.email} · Đăng nhập qua{" "}
                <span className="font-medium text-white">
                  {user.provider === "google" ? "Google" : "Email & Mật khẩu"}
                </span>
                {user.zaloPhone ? ` · Zalo: ${user.zaloPhone}` : ""}
              </p>
            </div>

            <div className="rounded-xl border border-[#10B981]/25 bg-[#0D231E] px-4 py-3 text-right">
              <p className="flex items-center justify-end gap-1.5 text-xs font-semibold text-[#34D399]">
                <Gift className="h-3.5 w-3.5" aria-hidden="true" />
                Quà tặng đã kích hoạt
              </p>
              <p className="mt-0.5 text-sm font-bold text-white">{user.giftedSkill}</p>
            </div>
          </div>
        </div>

        <h2 className="mt-8 font-headline text-lg font-bold text-white">
          Các bước bắt đầu tạo video đầu tiên
        </h2>
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="auth-card p-5">
            <div className="flex items-center gap-2 text-[#10B981]">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-wider">Hoàn tất</span>
            </div>
            <h3 className="mt-2 font-headline text-base font-bold text-white">
              1. Tài khoản &amp; Gói {user.plan}
            </h3>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Hồ sơ của bạn đã được cấp quyền gói Miễn phí kèm 1 Skill mẫu ({user.giftedSkill}).
            </p>
          </div>

          <div className="auth-card flex flex-col justify-between p-5">
            <div>
              <div className="flex items-center gap-2 text-[#FF6B2C]">
                <Download className="h-5 w-5" aria-hidden="true" />
                <span className="text-xs font-semibold uppercase tracking-wider">Bước tiếp theo</span>
              </div>
              <h3 className="mt-2 font-headline text-base font-bold text-white">
                2. Tải Web Studio
              </h3>
              <p className="mt-1 text-sm text-[#94A3B8]">
                Cài đặt Studio trên Windows để dựng video 2D/3D trực tiếp bằng GPU/CPU máy của bạn.
              </p>
            </div>
            <a
              href={STUDIO_DOWNLOAD_URL}
              onClick={(e) => {
                if (STUDIO_DOWNLOAD_URL.startsWith("#")) e.preventDefault();
              }}
              className="mt-4 inline-flex min-h-[40px] w-fit items-center gap-2 rounded-xl bg-[#FF6B2C] px-4 text-xs font-semibold text-white hover:bg-[#FF8049]"
            >
              <Download className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Tải Studio (P6)</span>
            </a>
          </div>

          <div className="auth-card p-5">
            <div className="flex items-center gap-2 text-[#94A3B8]">
              <Laptop className="h-5 w-5" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-wider">Giai đoạn P7</span>
            </div>
            <h3 className="mt-2 font-headline text-base font-bold text-white">
              3. Liên kết thiết bị (0/1)
            </h3>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Gói Free hỗ trợ kích hoạt 1 thiết bị. Quyền YouTube sẽ được cấp riêng trong Studio khi bạn kết nối kênh.
            </p>
          </div>

          <div className="auth-card p-5">
            <div className="flex items-center gap-2 text-[#94A3B8]">
              <Sparkles className="h-5 w-5" aria-hidden="true" />
              <span className="text-xs font-semibold uppercase tracking-wider">Giai đoạn P5</span>
            </div>
            <h3 className="mt-2 font-headline text-base font-bold text-white">
              4. Chọn Skill &amp; tạo video đầu tiên
            </h3>
            <p className="mt-1 text-sm text-[#94A3B8]">
              Khám phá Quán cà phê 3D, Stickman Basic và xuất video Shorts 9:16 1080p.
            </p>
            <div className="mt-3 flex items-center gap-2 text-xs text-[#94A3B8]">
              <Video className="h-3.5 w-3.5 text-[#10B981]" aria-hidden="true" />
              <span>Đã sở hữu: {user.giftedSkill}</span>
            </div>
          </div>
        </div>

        <p className="mt-8 text-center text-xs text-[#64748B]">
          Kiểm tra lại giao diện xác thực:{" "}
          <Link href="/login" className="text-[#CBD5E1] underline hover:text-white">
            Đăng nhập
          </Link>{" "}
          ·{" "}
          <Link href="/register" className="text-[#CBD5E1] underline hover:text-white">
            Đăng ký
          </Link>{" "}
          ·{" "}
          <Link href="/forgot-password" className="text-[#CBD5E1] underline hover:text-white">
            Khôi phục mật khẩu
          </Link>
        </p>
      </main>
    </div>
  );
}
