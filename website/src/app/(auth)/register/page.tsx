"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Gift,
  Loader2,
  Lock,
  Mail,
  MailCheck,
  Phone,
  Play,
  RefreshCw,
  User,
} from "lucide-react";
import { AuthSplitShell } from "@/components/auth/AuthSplitShell";
import { GoogleButton } from "@/components/auth/GoogleButton";
import { PasswordInput } from "@/components/auth/PasswordInput";
import { PasswordStrengthMeter } from "@/components/auth/PasswordStrengthMeter";
import { useAccessibleFormValidation } from "@/components/auth/useAccessibleFormValidation";
import {
  isValidVietnamesePhone,
  resendVerificationEmail,
  signInWithGoogle,
  signUpWithEmail,
  verifyEmail,
} from "@/lib/auth";

const REGISTER_BENEFITS = [
  "Tự xuất video Shorts 9:16 đầu tiên trong 10 phút",
  "Lưu trọn đời toàn bộ Skill đã sở hữu trong tài khoản",
  "Nhận miễn phí các bản nâng cấp Skill mới nhất",
];

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

const FIELD_IDS = {
  fullName: "register-fullname",
  email: "register-email",
  zaloPhone: "register-zalo",
  password: "register-password",
  terms: "accept-terms",
} as const;

export default function RegisterPage() {
  const router = useRouter();
  const verifyHeadingRef = useRef<HTMLHeadingElement | null>(null);

  const [step, setStep] = useState<"form" | "verify">("form");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [zaloPhone, setZaloPhone] = useState("");
  const [password, setPassword] = useState("");
  const [acceptTerms, setAcceptTerms] = useState(true);

  const [submitting, setSubmitting] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const [verifyCode, setVerifyCode] = useState("");
  const [demoCode, setDemoCode] = useState<string | null>(null);
  const [verifying, setVerifying] = useState(false);
  const [verifyError, setVerifyError] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);

  useEffect(() => {
    if (step === "verify") {
      verifyHeadingRef.current?.focus();
    }
  }, [step]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = setInterval(() => {
      setResendCooldown((prev) => (prev > 0 ? prev - 1 : 0));
    }, 1000);
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const validate = useCallback(() => {
    const errors: Partial<Record<keyof typeof FIELD_IDS, string>> = {};
    if (fullName.trim().length < 2) {
      errors.fullName = "Vui lòng nhập họ và tên (tối thiểu 2 ký tự).";
    }
    if (!email.trim()) {
      errors.email = "Vui lòng nhập địa chỉ email.";
    } else if (!EMAIL_RE.test(email.trim())) {
      errors.email = "Email chưa đúng định dạng (ví dụ: ban@gmail.com).";
    }
    if (zaloPhone.trim() && !isValidVietnamesePhone(zaloPhone)) {
      errors.zaloPhone = "Số Zalo cần bắt đầu bằng 03, 05, 07, 08 hoặc 09 và đủ 10 số.";
    }
    if (!password) {
      errors.password = "Vui lòng tạo mật khẩu.";
    } else if (password.length < 8) {
      errors.password = "Mật khẩu cần tối thiểu 8 ký tự.";
    }
    if (!acceptTerms) {
      errors.terms = "Bạn cần đồng ý Điều khoản sử dụng và Chính sách bảo mật.";
    }
    return errors;
  }, [acceptTerms, email, fullName, password, zaloPhone]);

  const { getFieldError, handleBlur, validateBeforeSubmit, resetValidation, liveMessage } =
    useAccessibleFormValidation(validate, FIELD_IDS);

  const fullNameError = getFieldError("fullName");
  const emailError = getFieldError("email");
  const zaloError = getFieldError("zaloPhone");
  const passwordError = getFieldError("password");
  const termsError = getFieldError("terms");

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setServerError(null);
    if (!validateBeforeSubmit()) return;

    setSubmitting(true);
    const result = await signUpWithEmail({
      fullName,
      email,
      zaloPhone,
      password,
    });
    setSubmitting(false);

    if (!result.ok) {
      setServerError(result.error || "Không thể tạo tài khoản. Vui lòng thử lại.");
      return;
    }

    if (result.requiresEmailVerification) {
      setDemoCode(result.demoCode || null);
      setVerifyCode("");
      setVerifyError(null);
      setResendCooldown(60);
      setStep("verify");
    } else {
      router.push("/dashboard");
    }
  }

  async function handleGoogleRegister() {
    setServerError(null);
    setGoogleLoading(true);
    const result = await signInWithGoogle("register");
    if (!result.ok) {
      setGoogleLoading(false);
      setServerError(result.error || "Không thể đăng ký nhanh bằng Google.");
      return;
    }
    if (result.session) {
      router.push("/dashboard");
    }
  }

  async function handleVerifySubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setVerifyError(null);
    if (!verifyCode.trim()) {
      setVerifyError("Vui lòng nhập mã xác thực 6 chữ số.");
      return;
    }

    setVerifying(true);
    const result = await verifyEmail({ email, code: verifyCode });
    setVerifying(false);

    if (!result.ok) {
      setVerifyError(result.error || "Mã xác thực chưa chính xác.");
      return;
    }
    router.push("/dashboard");
  }

  async function handleResendCode() {
    if (resendCooldown > 0) return;
    setVerifyError(null);
    const res = await resendVerificationEmail(email);
    if (!res.ok) {
      setVerifyError(res.error || "Không thể gửi lại mã xác thực.");
      return;
    }
    if (res.demoCode) setDemoCode(res.demoCode);
    setResendCooldown(60);
  }

  const leftShowcase = (
    <div className="w-full max-w-[385px]">
      <div className="rounded-2xl border border-[#10B981]/30 bg-[#0D1E1B]/90 p-5 shadow-[0_24px_64px_rgba(0,0,0,0.52)] backdrop-blur-md">
        <div className="flex items-center gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-white p-1 shadow-[0_0_24px_rgba(16,185,129,0.35)] ring-2 ring-[#10B981]/40">
            <img
              src="/images/mascot.png"
              alt="Mascot CatClip AI"
              className="h-full w-full rounded-full object-contain"
            />
          </span>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#10B981]/35 bg-[#10B981]/14 px-3 py-1 text-[11px] font-bold tracking-wide text-[#34D399]">
            <Gift className="h-3.5 w-3.5" aria-hidden="true" />
            QUÀ TẶNG THÀNH VIÊN MỚI
          </span>
        </div>

        {/* Exact warm desk illustration thumbnail from mockup */}
        <div className="relative mt-4 overflow-hidden rounded-xl border border-white/15 bg-black">
          <img
            src="/images/previews/skill-starter.jpg"
            alt="Bộ Skill Mẹo Hay Mỗi Ngày miễn phí"
            className="aspect-video w-full object-cover"
          />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-black/30 via-transparent to-black/15" />
          <span className="absolute left-2.5 top-2.5 rounded-md bg-[#10B981] px-2 py-0.5 text-[10px] font-bold tracking-wide text-white shadow">
            MIỄN PHÍ
          </span>
          <span className="absolute right-2.5 top-2.5 rounded-md border border-white/15 bg-[#0B0E14]/90 px-2 py-0.5 text-[10px] font-semibold text-white backdrop-blur-sm">
            Shorts 9:16
          </span>
          <span
            aria-hidden="true"
            className="absolute left-1/2 top-1/2 flex h-11 w-11 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full border border-white/30 bg-black/60 text-white backdrop-blur-sm"
          >
            <Play className="ml-0.5 h-5 w-5 fill-current" />
          </span>
        </div>

        <h2 className="mt-4 font-headline text-[1.2rem] font-bold leading-snug text-white">
          Tặng ngay 1 Skill Hoạt Hình Miễn Phí
        </h2>
        <p className="mt-1.5 text-[0.8125rem] leading-relaxed text-[#CBD5E1]">
          Tạo tài khoản xong là tải được ngay bộ Skill mẫu kèm video hướng dẫn 5 phút — không cần thẻ tín dụng, không cần biết lập trình.
        </p>
      </div>

      <ul className="mt-6 space-y-2.5 text-[0.875rem] text-[#CBD5E1]">
        {REGISTER_BENEFITS.map((item) => (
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
    <div className="w-full max-w-[450px] rounded-2xl border border-[#232C3F] bg-[#141925] p-6 shadow-[0_24px_64px_rgba(0,0,0,0.48)] sm:p-8">
      {step === "form" ? (
        <>
          <h1 id="register-heading" className="font-headline text-[1.6rem] font-bold tracking-tight text-white">
            Tạo tài khoản CatClip
          </h1>
          <p className="mt-1 text-sm text-[#94A3B8]">
            Bắt đầu tự động hóa kênh YouTube của bạn.
          </p>

          <div className="mt-5">
            <GoogleButton
              label="Đăng ký nhanh bằng Google"
              loading={googleLoading}
              disabled={submitting}
              onClick={handleGoogleRegister}
            />
          </div>

          <div className="my-4 flex items-center gap-3 text-xs text-[#64748B]">
            <span className="h-px flex-1 bg-[#232C3F]" aria-hidden="true" />
            <span>hoặc điền thông tin</span>
            <span className="h-px flex-1 bg-[#232C3F]" aria-hidden="true" />
          </div>

          <form method="POST" noValidate onSubmit={handleSubmit} className="space-y-3.5">
            <div className="space-y-1.5">
              <label htmlFor={FIELD_IDS.fullName} className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
                Họ và tên
              </label>
              <div className="relative">
                <User
                  className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                  aria-hidden="true"
                />
                <input
                  id={FIELD_IDS.fullName}
                  name="fullName"
                  type="text"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  onBlur={() => handleBlur("fullName")}
                  autoComplete="name"
                  enterKeyHint="next"
                  placeholder="Nguyễn Văn A"
                  required
                  aria-invalid={fullNameError ? "true" : "false"}
                  aria-describedby={fullNameError ? `${FIELD_IDS.fullName}-error` : undefined}
                  data-error={`${FIELD_IDS.fullName}-error`}
                  className={`auth-input pl-10 pr-4 placeholder:text-[#64748B] ${fullNameError ? "user-invalid-fallback" : ""}`}
                />
              </div>
              {fullNameError && (
                <p id={`${FIELD_IDS.fullName}-error`} className="auth-input-error-msg flex items-start gap-1.5 pt-0.5">
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" aria-hidden="true" />
                  <span>{fullNameError}</span>
                </p>
              )}
            </div>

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

            <div className="space-y-1.5">
              <label htmlFor={FIELD_IDS.zaloPhone} className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
                Số Zalo <span className="font-normal text-[#94A3B8]">(Không bắt buộc)</span>
              </label>
              <div className="relative">
                <Phone
                  className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
                  aria-hidden="true"
                />
                <input
                  id={FIELD_IDS.zaloPhone}
                  name="zaloPhone"
                  type="tel"
                  inputMode="tel"
                  value={zaloPhone}
                  onChange={(e) => setZaloPhone(e.target.value)}
                  onBlur={() => handleBlur("zaloPhone")}
                  autoComplete="tel"
                  enterKeyHint="next"
                  placeholder="09xx xxx xxx"
                  aria-invalid={zaloError ? "true" : "false"}
                  aria-describedby={
                    ["register-zalo-hint", zaloError ? `${FIELD_IDS.zaloPhone}-error` : undefined]
                      .filter(Boolean)
                      .join(" ")
                  }
                  className={`auth-input pl-10 pr-4 placeholder:text-[#64748B] ${zaloError ? "user-invalid-fallback" : ""}`}
                />
              </div>
              <p id="register-zalo-hint" className="text-[11px] text-[#818CF8]">
                Để đội ngũ gửi link nhóm &amp; hỗ trợ cài đặt nhanh
              </p>
              {zaloError && (
                <p id={`${FIELD_IDS.zaloPhone}-error`} className="auth-input-error-msg flex items-start gap-1.5 pt-0.5">
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" aria-hidden="true" />
                  <span>{zaloError}</span>
                </p>
              )}
            </div>

            <PasswordInput
              id={FIELD_IDS.password}
              name="password"
              label="Mật khẩu"
              value={password}
              onChange={setPassword}
              onBlur={() => handleBlur("password")}
              autoComplete="new-password"
              placeholder="Tối thiểu 8 ký tự"
              minLength={8}
              enterKeyHint="done"
              hintId="register-password-strength"
              error={passwordError}
              childrenBelow={
                <PasswordStrengthMeter id="register-password-strength" password={password} />
              }
            />

            <div className="space-y-1 pt-0.5">
              <label className="flex cursor-pointer items-start gap-2.5 text-[0.8125rem] leading-snug text-[#CBD5E1]">
                <input
                  type="checkbox"
                  id={FIELD_IDS.terms}
                  name="acceptTerms"
                  checked={acceptTerms}
                  onChange={(e) => setAcceptTerms(e.target.checked)}
                  onBlur={() => handleBlur("terms")}
                  required
                  aria-invalid={termsError ? "true" : "false"}
                  aria-describedby={termsError ? `${FIELD_IDS.terms}-error` : undefined}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-[#33415C] bg-[#0E121B] accent-[#FF6B2C]"
                />
                <span>
                  Tôi đồng ý với{" "}
                  <a href="#terms" onClick={(e) => e.preventDefault()} className="text-white underline hover:text-[#FF8049]">
                    Điều khoản sử dụng
                  </a>{" "}
                  và{" "}
                  <a href="#privacy" onClick={(e) => e.preventDefault()} className="text-white underline hover:text-[#FF8049]">
                    Chính sách bảo mật
                  </a>
                </span>
              </label>
              {termsError && (
                <p id={`${FIELD_IDS.terms}-error`} className="auth-input-error-msg pl-6">
                  {termsError}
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

            <button type="submit" disabled={submitting || googleLoading} className="auth-btn-primary mt-1 text-sm">
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  <span>Đang tạo tài khoản...</span>
                </>
              ) : (
                <>
                  <span>Tạo tài khoản &amp; Nhận Skill Miễn Phí</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </>
              )}
            </button>
          </form>

          <p className="mt-4 text-center text-[0.8125rem] text-[#94A3B8]">
            Đã có tài khoản?{" "}
            <Link
              href="/login"
              className="font-semibold text-[#FF6B2C] transition-colors hover:text-[#FF8049] hover:underline"
            >
              Đăng nhập ngay
            </Link>
          </p>
        </>
      ) : (
        /* Step 2: Xác thực email */
        <div>
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-full border border-[#10B981]/35 bg-[#10B981]/14 text-[#10B981] shadow-[0_0_24px_rgba(16,185,129,0.2)]">
            <MailCheck className="h-6 w-6" aria-hidden="true" />
          </div>
          <h1
            id="verify-heading"
            ref={verifyHeadingRef}
            tabIndex={-1}
            className="mt-4 text-center font-headline text-[1.5rem] font-bold tracking-tight text-white outline-none"
          >
            Xác thực email của bạn
          </h1>
          <p className="mt-2 text-center text-sm leading-relaxed text-[#94A3B8]">
            Chúng tôi đã gửi mã xác thực 6 chữ số tới{" "}
            <span className="font-medium text-white">{email.trim()}</span>. Xác thực xong bạn sẽ nhận ngay gói{" "}
            <span className="font-semibold text-[#10B981]">Miễn phí</span> và 1 Skill hoạt hình.
          </p>

          {demoCode && (
            <div
              role="status"
              className="mt-4 rounded-xl border border-[#10B981]/25 bg-[#0D231E] p-3 text-center text-xs text-[#D1FAE5]"
            >
              <p>
                Chế độ Demo cục bộ: mã xác thực của bạn là{" "}
                <strong className="font-mono text-sm tracking-widest text-[#34D399]">
                  {demoCode}
                </strong>
              </p>
              <button
                type="button"
                onClick={() => setVerifyCode(demoCode)}
                className="mt-1.5 cursor-pointer font-semibold text-[#FF6B2C] hover:underline"
              >
                Điền nhanh mã này
              </button>
            </div>
          )}

          <form method="POST" noValidate onSubmit={handleVerifySubmit} className="mt-5 space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="verify-otp" className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
                Mã xác thực (6 chữ số)
              </label>
              <input
                id="verify-otp"
                name="code"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                maxLength={6}
                value={verifyCode}
                onChange={(e) => {
                  setVerifyCode(e.target.value.replace(/\D/g, ""));
                  if (verifyError) setVerifyError(null);
                }}
                placeholder="123456"
                className="auth-input px-4 text-center font-mono text-lg tracking-[0.4em] placeholder:text-[#64748B]"
              />
            </div>

            {verifyError && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-xl border border-[#EF4444]/35 bg-[#EF4444]/10 p-3 text-xs text-[#FCA5A5]"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" aria-hidden="true" />
                <span>{verifyError}</span>
              </div>
            )}

            <button type="submit" disabled={verifying} className="auth-btn-primary text-sm">
              {verifying ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                  <span>Đang xác thực...</span>
                </>
              ) : (
                <>
                  <span>Xác nhận &amp; Mở Dashboard</span>
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </>
              )}
            </button>
          </form>

          <div className="mt-4 flex items-center justify-between gap-2 border-t border-[#232C3F] pt-4 text-xs">
            <button
              type="button"
              onClick={handleResendCode}
              disabled={resendCooldown > 0}
              className="inline-flex cursor-pointer items-center gap-1 font-medium text-[#10B981] hover:underline disabled:cursor-not-allowed disabled:text-[#64748B] disabled:no-underline"
            >
              <RefreshCw className="h-3 w-3" aria-hidden="true" />
              <span>{resendCooldown > 0 ? `Gửi lại mã (${resendCooldown}s)` : "Gửi lại mã"}</span>
            </button>
            <button
              type="button"
              onClick={() => {
                resetValidation();
                setStep("form");
                setVerifyError(null);
              }}
              className="cursor-pointer font-semibold text-[#FF6B2C] hover:underline"
            >
              Dùng email khác
            </button>
          </div>
        </div>
      )}
    </div>
  );

  const rightFooter = (
    <div className="mt-4 flex max-w-[450px] flex-col items-center gap-1 text-center text-[11px] text-[#64748B]">
      <p className="inline-flex items-center gap-1.5 text-[#94A3B8]">
        <Lock className="h-3.5 w-3.5 text-[#10B981]" aria-hidden="true" />
        <span>Kết nối bảo mật HTTPS • Không gửi spam</span>
      </p>
    </div>
  );

  return (
    <AuthSplitShell
      accent="emerald"
      zaloText="Cần tư vấn trước khi đăng ký? Nhắn Zalo"
      leftLabel="Quà tặng thành viên mới"
      rightLabelledBy={step === "form" ? "register-heading" : "verify-heading"}
      leftContent={leftShowcase}
      rightContent={rightCard}
      rightFooter={rightFooter}
      liveMessage={liveMessage}
    />
  );
}
