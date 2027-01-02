"use client";

import { Suspense, useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  KeyRound,
  Loader2,
  Mail,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { AuthHeader } from "@/components/auth/AuthHeader";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { PasswordStrengthMeter } from "@/components/auth/PasswordStrengthMeter";
import { ZaloHelpPill } from "@/components/auth/ZaloHelpPill";
import { useAccessibleFormValidation } from "@/components/auth/useAccessibleFormValidation";
import {
  confirmPasswordReset,
  isRemoteAuthConfigured,
  requestPasswordReset,
} from "@/lib/auth";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const REQUEST_IDS = {
  email: "forgot-email",
} as const;

const RESET_IDS = {
  newPassword: "reset-new-password",
} as const;

function ForgotPasswordContent() {
  const searchParams = useSearchParams();
  const initialResetMode = searchParams.get("mode") === "reset";
  const initialEmail = searchParams.get("email") || "";

  const resetHeadingRef = useRef<HTMLHeadingElement | null>(null);
  const sentHeadingRef = useRef<HTMLHeadingElement | null>(null);

  const [view, setView] = useState<"input" | "sent" | "reset" | "done">(
    initialResetMode ? "reset" : "input"
  );
  const [email, setEmail] = useState(initialEmail);
  const [sentToEmail, setSentToEmail] = useState<string>("");
  const [cooldown, setCooldown] = useState(0);
  const [submitting, setSubmitting] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);
  const [newPassword, setNewPassword] = useState("");

  const showDemoResetLink = !isRemoteAuthConfigured();

  useEffect(() => {
    if (view === "sent") sentHeadingRef.current?.focus();
    if (view === "reset") resetHeadingRef.current?.focus();
  }, [view]);

  useEffect(() => {
    if (cooldown <= 0) return;
    const timer = setInterval(() => {
      setCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [cooldown]);

  const validateRequest = useCallback(() => {
    const errors: Partial<Record<keyof typeof REQUEST_IDS, string>> = {};
    if (!email.trim()) {
      errors.email = "Vui lòng nhập email đã đăng ký.";
    } else if (!EMAIL_RE.test(email.trim())) {
      errors.email = "Email chưa đúng định dạng (ví dụ: ban@gmail.com).";
    }
    return errors;
  }, [email]);

  const validateReset = useCallback(() => {
    const errors: Partial<Record<keyof typeof RESET_IDS, string>> = {};
    if (!newPassword) {
      errors.newPassword = "Vui lòng nhập mật khẩu mới.";
    } else if (newPassword.length < 8) {
      errors.newPassword = "Mật khẩu mới cần tối thiểu 8 ký tự.";
    }
    return errors;
  }, [newPassword]);

  const requestValidation = useAccessibleFormValidation(validateRequest, REQUEST_IDS);
  const resetValidation = useAccessibleFormValidation(validateReset, RESET_IDS);

  const emailError = requestValidation.getFieldError("email");
  const newPasswordError = resetValidation.getFieldError("newPassword");

  async function handleRequestSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setServerError(null);
    if (!requestValidation.validateBeforeSubmit()) return;

    setSubmitting(true);
    const res = await requestPasswordReset(email);
    setSubmitting(false);

    if (!res.ok) {
      setServerError(res.error || "Không thể gửi liên kết khôi phục.");
      return;
    }

    setSentToEmail(email.trim());
    setCooldown(60);
    setView("sent");
  }

  async function handleResend() {
    if (!sentToEmail || cooldown > 0) return;
    setServerError(null);
    const res = await requestPasswordReset(sentToEmail);
    if (!res.ok) {
      setServerError(res.error || "Không thể gửi lại liên kết khôi phục.");
      return;
    }
    setCooldown(60);
  }

  async function handleResetSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setServerError(null);
    if (!resetValidation.validateBeforeSubmit()) return;

    setSubmitting(true);
    const targetEmail = sentToEmail || email;
    const res = await confirmPasswordReset({ email: targetEmail, newPassword });
    setSubmitting(false);

    if (!res.ok) {
      setServerError(res.error || "Không thể cập nhật mật khẩu mới.");
      return;
    }
    setView("done");
  }

  function handleEnterDifferentEmail() {
    setServerError(null);
    setCooldown(0);
    setEmail(sentToEmail);
    requestValidation.resetValidation();
    setView("input");
    setTimeout(() => {
      document.getElementById(REQUEST_IDS.email)?.focus();
    }, 0);
  }

  return (
    <div className="ambient-forgot-center relative min-h-dvh overflow-x-clip">
      <AuthHeader showLoginButton />

      <div aria-live="polite" className="visually-hidden">
        {view === "input" ? requestValidation.liveMessage : resetValidation.liveMessage}
      </div>

      <main className="flex min-h-dvh flex-col items-center justify-center px-5 pb-12 pt-24 sm:px-8">
        <div className="w-full max-w-[450px] rounded-2xl border border-[#232C3F] bg-[#141925] p-7 shadow-[0_24px_64px_rgba(0,0,0,0.52)] sm:p-8">
          {/* State 1: Input email */}
          {view === "input" && (
            <>
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#FF6B2C]/30 bg-[#FF6B2C]/14 text-[#FF6B2C] shadow-[0_0_24px_rgba(255,107,44,0.2)]">
                <KeyRound className="h-5 w-5" aria-hidden="true" />
              </div>
              <h1 className="mt-4 text-center font-headline text-[1.625rem] font-bold tracking-tight text-white">
                Khôi phục mật khẩu
              </h1>
              <p className="mt-2 text-center text-[0.84rem] leading-relaxed text-[#94A3B8]">
                Nhập địa chỉ email bạn đã đăng ký với CatClip. Chúng tôi sẽ gửi liên kết đặt lại mật khẩu ngay lập tức.
              </p>

              <form method="POST" noValidate onSubmit={handleRequestSubmit} className="mt-6 space-y-4">
                <div className="space-y-1.5">
                  <label htmlFor={REQUEST_IDS.email} className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
                    Email đăng ký
                  </label>
                  <div className="relative">
                    <Mail
                      className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                      aria-hidden="true"
                    />
                    <input
                      id={REQUEST_IDS.email}
                      name="email"
                      type="email"
                      value={email}
                      onChange={(e) => {
                        setEmail(e.target.value);
                        if (serverError) setServerError(null);
                      }}
                      onBlur={() => requestValidation.handleBlur("email")}
                      autoComplete="username"
                      spellCheck={false}
                      autoCapitalize="none"
                      enterKeyHint="done"
                      placeholder="ban@gmail.com"
                      required
                      aria-invalid={emailError ? "true" : "false"}
                      aria-describedby={emailError ? `${REQUEST_IDS.email}-error` : undefined}
                      data-error={`${REQUEST_IDS.email}-error`}
                      className={`auth-input pl-10 pr-4 placeholder:text-[#64748B] ${emailError ? "user-invalid-fallback" : ""}`}
                    />
                  </div>
                  {emailError && (
                    <p
                      id={`${REQUEST_IDS.email}-error`}
                      className="auth-input-error-msg flex items-start gap-1.5 pt-0.5"
                    >
                      <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" aria-hidden="true" />
                      <span>{emailError}</span>
                    </p>
                  )}
                </div>

                {serverError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-xl border border-[#EF4444]/35 bg-[#EF4444]/10 p-3 text-xs text-[#FCA5A5]"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
                    <span>{serverError}</span>
                  </div>
                )}

                <button type="submit" disabled={submitting} className="auth-btn-primary text-sm">
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      <span>Đang gửi liên kết...</span>
                    </>
                  ) : (
                    <>
                      <span>Gửi liên kết khôi phục</span>
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </>
                  )}
                </button>
              </form>
            </>
          )}

          {/* State 2: Smooth transition inside same card after send success */}
          {view === "sent" && (
            <div role="status" className="text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-[#10B981]/35 bg-[#10B981]/14 text-[#10B981] shadow-[0_0_28px_rgba(16,185,129,0.28)]">
                <CheckCircle2 className="h-7 w-7" aria-hidden="true" />
              </div>

              <h1
                ref={sentHeadingRef}
                tabIndex={-1}
                className="mt-5 font-headline text-[1.5rem] font-bold tracking-tight text-white outline-none"
              >
                Kiểm tra hộp thư của bạn
              </h1>

              <div className="mt-4 rounded-xl border border-[#10B981]/25 bg-[#0D231E] p-4 text-left text-[0.84rem] leading-relaxed text-[#D1FAE5]">
                Đã gửi hướng dẫn khôi phục tới{" "}
                <strong className="font-semibold text-white">{sentToEmail}</strong>. Vui lòng kiểm tra thêm mục Quảng cáo hoặc Spam.
              </div>

              {serverError && (
                <div
                  role="alert"
                  className="mt-3 flex items-start gap-2 rounded-xl border border-[#EF4444]/35 bg-[#EF4444]/10 p-3 text-left text-xs text-[#FCA5A5]"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
                  <span>{serverError}</span>
                </div>
              )}

              <button
                type="button"
                onClick={handleResend}
                disabled={cooldown > 0}
                className="mt-5 flex min-h-[46px] w-full cursor-pointer items-center justify-center gap-2 rounded-xl border border-[#232C3F] bg-[#1A2133] px-4 text-sm font-semibold text-white transition-colors hover:border-[#33415C] hover:bg-[#222B42] disabled:cursor-not-allowed disabled:opacity-65"
              >
                <RefreshCw className="h-4 w-4 text-[#10B981]" aria-hidden="true" />
                <span>
                  {cooldown > 0 ? `Gửi lại liên kết (${cooldown}s)` : "Gửi lại liên kết"}
                </span>
              </button>

              <div className="mt-3.5 flex flex-col items-center gap-2 text-xs">
                <button
                  type="button"
                  onClick={handleEnterDifferentEmail}
                  className="cursor-pointer font-semibold text-[#FF6B2C] transition-colors hover:text-[#FF8049] hover:underline"
                >
                  Nhập lại email khác
                </button>
                {showDemoResetLink && (
                  <button
                    type="button"
                    onClick={() => {
                      setServerError(null);
                      setView("reset");
                    }}
                    className="cursor-pointer font-medium text-[#34D399] hover:underline"
                  >
                    Mở liên kết đặt lại mật khẩu (Demo) →
                  </button>
                )}
              </div>
            </div>
          )}

          {/* State 3: Reset new password */}
          {view === "reset" && (
            <>
              <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#FF6B2C]/30 bg-[#FF6B2C]/14 text-[#FF6B2C]">
                <KeyRound className="h-5 w-5" aria-hidden="true" />
              </div>
              <h1
                ref={resetHeadingRef}
                tabIndex={-1}
                className="mt-4 text-center font-headline text-[1.5rem] font-bold tracking-tight text-white outline-none"
              >
                Đặt lại mật khẩu mới
              </h1>
              <p className="mt-1.5 text-center text-sm text-[#94A3B8]">
                Tạo mật khẩu mới cho tài khoản{" "}
                <span className="font-medium text-white">{sentToEmail || email || "của bạn"}</span>.
              </p>

              <form method="POST" noValidate onSubmit={handleResetSubmit} className="mt-6 space-y-4">
                <PasswordInput
                  id={RESET_IDS.newPassword}
                  name="newPassword"
                  label="Mật khẩu mới"
                  value={newPassword}
                  onChange={setNewPassword}
                  onBlur={() => resetValidation.handleBlur("newPassword")}
                  autoComplete="new-password"
                  placeholder="Tối thiểu 8 ký tự"
                  minLength={8}
                  enterKeyHint="done"
                  hintId="reset-password-strength"
                  error={newPasswordError}
                  childrenBelow={
                    <PasswordStrengthMeter id="reset-password-strength" password={newPassword} />
                  }
                />

                {serverError && (
                  <div
                    role="alert"
                    className="flex items-start gap-2 rounded-xl border border-[#EF4444]/35 bg-[#EF4444]/10 p-3 text-xs text-[#FCA5A5]"
                  >
                    <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
                    <span>{serverError}</span>
                  </div>
                )}

                <button type="submit" disabled={submitting} className="auth-btn-primary text-sm">
                  {submitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                      <span>Đang cập nhật...</span>
                    </>
                  ) : (
                    <>
                      <span>Cập nhật mật khẩu</span>
                      <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </>
                  )}
                </button>
              </form>
            </>
          )}

          {/* State 4: Reset complete */}
          {view === "done" && (
            <div className="text-center">
              <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-full border border-[#10B981]/35 bg-[#10B981]/14 text-[#10B981]">
                <CheckCircle2 className="h-7 w-7" aria-hidden="true" />
              </div>
              <h1 className="mt-4 font-headline text-[1.5rem] font-bold tracking-tight text-white">
                Đã cập nhật mật khẩu
              </h1>
              <p className="mt-2 text-sm leading-relaxed text-[#94A3B8]">
                Mật khẩu mới đã sẵn sàng. Bạn có thể đăng nhập lại ngay bây giờ.
              </p>
              <Link href="/login" className="auth-btn-primary mt-6 text-sm">
                <span>Đi tới Đăng nhập</span>
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Link>
            </div>
          )}

          {/* Shared bottom link back to login */}
          {view !== "done" && (
            <div className="mt-6 border-t border-[#232C3F]/80 pt-5 text-center">
              <Link
                href="/login"
                className="inline-flex items-center gap-1.5 text-[0.8125rem] font-medium text-[#CBD5E1] transition-colors hover:text-white"
              >
                <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Quay lại trang Đăng nhập</span>
              </Link>
            </div>
          )}
        </div>

        {/* Immediately below card: Zalo help pill + expiry reassurance */}
        <div className="mt-7 flex flex-col items-center gap-3 text-center">
          <ZaloHelpPill text="Quên luôn email đăng ký? Nhắn Zalo 24/7 hỗ trợ mở lại" />
          <p className="inline-flex items-center gap-1.5 text-[11px] text-[#94A3B8]">
            <ShieldCheck className="h-3.5 w-3.5 text-[#10B981]" aria-hidden="true" />
            <span>Liên kết bảo mật có hiệu lực trong vòng 15 phút</span>
          </p>
        </div>
      </main>
    </div>
  );
}

export default function ForgotPasswordPage() {
  return (
    <Suspense
      fallback={
        <div className="ambient-forgot-center flex min-h-dvh items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-[#FF6B2C]" aria-hidden="true" />
        </div>
      }
    >
      <ForgotPasswordContent />
    </Suspense>
  );
}
