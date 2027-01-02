"use client";

import { useCallback, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Lock,
  Mail,
  Play,
  X,
} from "lucide-react";
import { AuthSplitShell } from "@/components/auth/AuthSplitShell";
import { GoogleButton } from "@/components/auth/GoogleButton";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { useAccessibleFormValidation } from "@/components/auth/useAccessibleFormValidation";
import { signInWithEmail, signInWithGoogle } from "@/lib/auth";

const LOGIN_BENEFITS = [
  "Truy cập & tải lại toàn bộ Skill đã sở hữu trọn đời",
  "Quản lý tiến độ render trên Web Studio mọi lúc",
  "Nhận miễn phí các bản nâng cấp Skill mới nhất",
];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const FIELD_IDS = {
  email: "login-email",
  password: "login-password",
} as const;

export default function LoginPage() {
  const router = useRouter();
  const dialogRef = useRef<HTMLDialogElement | null>(null);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [remember, setRemember] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [needsVerify, setNeedsVerify] = useState(false);

  const validate = useCallback(() => {
    const errors: Partial<Record<keyof typeof FIELD_IDS, string>> = {};
    if (!email.trim()) {
      errors.email = "Vui lòng nhập địa chỉ email của bạn.";
    } else if (!EMAIL_RE.test(email.trim())) {
      errors.email = "Email chưa đúng định dạng (ví dụ: ban@gmail.com).";
    }
    if (!password) {
      errors.password = "Vui lòng nhập mật khẩu.";
    }
    return errors;
  }, [email, password]);

  const { getFieldError, handleBlur, validateBeforeSubmit, liveMessage } =
    useAccessibleFormValidation(validate, FIELD_IDS);

  const emailError = getFieldError("email");
  const passwordError = getFieldError("password");

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setServerError(null);
    setNeedsVerify(false);
    if (!validateBeforeSubmit()) return;

    setSubmitting(true);
    const result = await signInWithEmail({ email, password, remember });
    setSubmitting(false);

    if (!result.ok) {
      setServerError(result.error || "Đăng nhập thất bại. Vui lòng thử lại.");
      setNeedsVerify(result.code === "EMAIL_NOT_VERIFIED");
      return;
    }

    router.push("/dashboard");
  }

  async function handleGoogleLogin() {
    setServerError(null);
    setGoogleLoading(true);
    const result = await signInWithGoogle("login");
    if (!result.ok) {
      setGoogleLoading(false);
      setServerError(result.error || "Không thể đăng nhập bằng Google.");
      return;
    }
    if (result.session) {
      router.push("/dashboard");
    }
  }

  const leftShowcase = (
    <div className="flex flex-col items-center text-center">
      {/* Vertical 9:16 video preview frame using exact cafe 2D-on-3D illustration */}
      <div className="group relative aspect-[9/16] w-[240px] overflow-hidden rounded-2xl border border-[#263044] bg-[#0E121B] shadow-[0_24px_64px_rgba(0,0,0,0.62)]">
        <img
          src="/images/previews/cafe-3d-short.jpg"
          alt="Video mẫu Quán cà phê 3D — 9:16 Shorts"
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-[1.03]"
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/75 via-transparent to-black/25" />

        {/* Top overlay badges: ● 9:16 Shorts (left) & 0:16 (right) */}
        <div className="absolute inset-x-2.5 top-2.5 flex items-center justify-between">
          <span className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-[#0B0E14]/90 px-2.5 py-1 text-[10px] font-semibold text-white backdrop-blur-md">
            <span className="h-1.5 w-1.5 rounded-full bg-[#10B981]" aria-hidden="true" />
            9:16 Shorts
          </span>
          <span className="rounded-md border border-white/15 bg-[#0B0E14]/90 px-2 py-0.5 font-mono text-[10px] font-semibold text-[#CBD5E1] backdrop-blur-md">
            0:16
          </span>
        </div>

        {/* Center orange Play button */}
        <button
          type="button"
          onClick={() => dialogRef.current?.showModal()}
          aria-label="Xem trước video mẫu Quán cà phê 3D"
          className="absolute left-1/2 top-1/2 flex h-14 w-14 -translate-x-1/2 -translate-y-1/2 cursor-pointer items-center justify-center rounded-full bg-[#FF6B2C] text-white shadow-[0_0_0_8px_rgba(255,107,44,0.22),0_12px_28px_rgba(255,107,44,0.45)] transition-transform duration-150 hover:scale-105 hover:bg-[#FF8049]"
        >
          <Play className="ml-0.5 h-6 w-6 fill-current" aria-hidden="true" />
        </button>

        {/* Bottom Shorts subtitle */}
        <div className="absolute inset-x-2.5 bottom-2.5 rounded-xl border border-[#FACC15]/30 bg-[#0B0E14]/92 px-3 py-2 text-center backdrop-blur-md">
          <p className="text-[11px] font-semibold text-[#FACC15]">
            &ldquo;Ủa, mình có cần 3 ly đâu?&rdquo;
          </p>
        </div>
      </div>

      <h2 className="mt-7 max-w-[360px] font-headline text-[1.5rem] font-bold leading-snug tracking-tight text-white">
        Tự động hóa kênh YouTube chỉ từ 1 câu ý tưởng
      </h2>

      <ul className="mt-5 w-full max-w-[365px] space-y-2.5 text-left text-[0.875rem] text-[#CBD5E1]">
        {LOGIN_BENEFITS.map((item) => (
          <li key={item} className="flex items-start gap-2.5">
            <CheckCircle2
              className="mt-0.5 h-4 w-4 shrink-0 text-[#10B981]"
              aria-hidden="true"
            />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );

  const rightCard = (
    <div className="w-full max-w-[440px] rounded-2xl border border-[#232C3F] bg-[#141925] p-7 shadow-[0_24px_64px_rgba(0,0,0,0.48)] sm:p-8">
      <h1 id="login-heading" className="font-headline text-[1.625rem] font-bold tracking-tight text-white">
        Chào mừng trở lại
      </h1>
      <p className="mt-1.5 text-sm text-[#94A3B8]">
        Đăng nhập để mở Kho Skill và quản lý kênh của bạn.
      </p>

      <div className="mt-6">
        <GoogleButton
          label="Tiếp tục với Google"
          loading={googleLoading}
          disabled={submitting}
          onClick={handleGoogleLogin}
        />
      </div>

      <div className="my-5 flex items-center gap-3 text-xs text-[#64748B]">
        <span className="h-px flex-1 bg-[#232C3F]" aria-hidden="true" />
        <span>hoặc đăng nhập bằng Email</span>
        <span className="h-px flex-1 bg-[#232C3F]" aria-hidden="true" />
      </div>

      <form method="POST" noValidate onSubmit={handleSubmit} className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor={FIELD_IDS.email} className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
            Email
          </label>
          <div className="relative">
            <Mail
              className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
              aria-hidden="true"
            />
            <input
              id={FIELD_IDS.email}
              name="email"
              type="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (serverError) setServerError(null);
              }}
              onBlur={() => handleBlur("email")}
              autoComplete="username"
              spellCheck={false}
              autoCapitalize="none"
              enterKeyHint="next"
              placeholder="ban@gmail.com"
              required
              aria-invalid={emailError ? "true" : "false"}
              aria-describedby={emailError ? `${FIELD_IDS.email}-error` : undefined}
              data-error={`${FIELD_IDS.email}-error`}
              className={`auth-input pl-10 pr-4 placeholder:text-[#64748B] ${emailError ? "user-invalid-fallback" : ""}`}
            />
          </div>
          {emailError && (
            <p id={`${FIELD_IDS.email}-error`} className="auth-input-error-msg flex items-start gap-1.5 pt-0.5">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" aria-hidden="true" />
              <span>{emailError}</span>
            </p>
          )}
        </div>

        <PasswordInput
          id={FIELD_IDS.password}
          name="password"
          label="Mật khẩu"
          value={password}
          onChange={(val) => {
            setPassword(val);
            if (serverError) setServerError(null);
          }}
          onBlur={() => handleBlur("password")}
          autoComplete="current-password"
          placeholder="Nhập mật khẩu"
          enterKeyHint="done"
          error={passwordError}
        />

        <div className="flex items-center justify-between gap-3 pt-0.5 text-[0.8125rem]">
          <label className="inline-flex cursor-pointer items-center gap-2 text-[#CBD5E1]">
            <input
              type="checkbox"
              id="remember-me"
              name="remember"
              checked={remember}
              onChange={(e) => setRemember(e.target.checked)}
              className="h-4 w-4 rounded border-[#33415C] bg-[#0E121B] accent-[#FF6B2C]"
            />
            <span>Ghi nhớ đăng nhập</span>
          </label>

          <Link
            href="/forgot-password"
            className="font-medium text-[#FF6B2C] transition-colors hover:text-[#FF8049] hover:underline"
          >
            Quên mật khẩu?
          </Link>
        </div>

        {serverError && (
          <div
            role="alert"
            className="rounded-xl border border-[#EF4444]/35 bg-[#EF4444]/10 p-3 text-xs leading-relaxed text-[#FCA5A5]"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
              <div className="space-y-1">
                <p>{serverError}</p>
                {needsVerify && (
                  <Link
                    href="/register"
                    className="inline-block font-semibold text-white underline hover:text-[#FF8049]"
                  >
                    Chuyển tới trang Đăng ký / Xác thực email →
                  </Link>
                )}
              </div>
            </div>
          </div>
        )}

        <button type="submit" disabled={submitting || googleLoading} className="auth-btn-primary mt-1 text-sm">
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              <span>Đang đăng nhập...</span>
            </>
          ) : (
            <>
              <span>Đăng nhập</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </>
          )}
        </button>
      </form>

      <p className="mt-5 flex flex-wrap items-center justify-center gap-1.5 text-center text-[0.8125rem] text-[#94A3B8]">
        <span>Chưa có tài khoản?</span>
        <Link
          href="/register"
          className="font-semibold text-[#FF6B2C] transition-colors hover:text-[#FF8049] hover:underline"
        >
          Đăng ký miễn phí
        </Link>
        <span className="rounded-full border border-[#10B981]/30 bg-[#10B981]/12 px-2 py-0.5 text-[11px] font-semibold text-[#34D399]">
          Tặng 1 Skill
        </span>
      </p>
    </div>
  );

  const rightFooter = (
    <div className="mt-5 flex max-w-[440px] flex-col items-center gap-1.5 text-center text-[11px] text-[#64748B]">
      <p className="inline-flex items-center gap-1.5 text-[#94A3B8]">
        <Lock className="h-3.5 w-3.5 text-[#10B981]" aria-hidden="true" />
        <span>Kết nối bảo mật HTTPS</span>
      </p>
      <p>
        Bằng việc tiếp tục, bạn đồng ý với{" "}
        <a href="#terms" onClick={(e) => e.preventDefault()} className="text-[#94A3B8] underline hover:text-white">
          Điều khoản sử dụng
        </a>{" "}
        và{" "}
        <a href="#privacy" onClick={(e) => e.preventDefault()} className="text-[#94A3B8] underline hover:text-white">
          Chính sách bảo mật
        </a>
      </p>
    </div>
  );

  return (
    <>
      <AuthSplitShell
        accent="warm"
        zaloText="Cần hỗ trợ đăng nhập? Nhắn Zalo ngay"
        leftLabel="Giới thiệu CatClip AI"
        rightLabelledBy="login-heading"
        leftContent={leftShowcase}
        rightContent={rightCard}
        rightFooter={rightFooter}
        liveMessage={liveMessage}
      />

      {/* Native accessible preview dialog for the 9:16 demo card */}
      <dialog
        ref={dialogRef}
        className="demo-dialog"
        aria-labelledby="demo-dialog-title"
        onClick={(e) => {
          if (e.target === dialogRef.current) dialogRef.current?.close();
        }}
      >
        <div className="p-5 sm:p-6">
          <div className="flex items-start justify-between gap-4">
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/30 bg-[#10B981]/10 px-2.5 py-0.5 text-[11px] font-semibold text-[#34D399]">
                Skill Quán cà phê 2D-trên-3D
              </span>
              <h3 id="demo-dialog-title" className="mt-2 font-headline text-lg font-bold text-white">
                Mua 2 tặng 1 — Bản dựng mẫu 9:16
              </h3>
            </div>
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              aria-label="Đóng cửa sổ xem trước"
              className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-lg border border-[#232C3F] text-[#94A3B8] hover:bg-[#1C2333] hover:text-white"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          <div className="mt-4 overflow-hidden rounded-xl border border-[#263044] bg-black">
            <img
              src="/images/previews/skill-2d3d.jpg"
              alt="Khung hình mẫu Đời Thường 2D-trên-3D"
              className="aspect-video w-full object-cover"
            />
          </div>

          <dl className="mt-4 grid grid-cols-3 gap-2 text-center text-xs">
            <div className="rounded-lg border border-[#232C3F] bg-[#0E121B] p-2.5">
              <dt className="text-[#94A3B8]">Độ dài</dt>
              <dd className="mt-0.5 font-semibold text-white">16 giây</dd>
            </div>
            <div className="rounded-lg border border-[#232C3F] bg-[#0E121B] p-2.5">
              <dt className="text-[#94A3B8]">Thời gian dựng</dt>
              <dd className="mt-0.5 font-semibold text-[#10B981]">~2 phút</dd>
            </div>
            <div className="rounded-lg border border-[#232C3F] bg-[#0E121B] p-2.5">
              <dt className="text-[#94A3B8]">Độ phân giải</dt>
              <dd className="mt-0.5 font-semibold text-white">9:16 · 60 FPS</dd>
            </div>
          </dl>

          <div className="mt-5 flex items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              className="min-h-[42px] cursor-pointer rounded-xl border border-[#232C3F] px-4 text-xs font-semibold text-[#CBD5E1] hover:bg-[#1C2333]"
            >
              Đóng
            </button>
            <Link
              href="/register"
              className="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-[#FF6B2C] px-4 text-xs font-semibold text-white hover:bg-[#FF8049]"
            >
              <span>Thử Skill Miễn Phí</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>
      </dialog>
    </>
  );
}
