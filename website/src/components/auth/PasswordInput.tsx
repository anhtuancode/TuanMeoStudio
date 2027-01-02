"use client";

import { useState } from "react";
import { Eye, EyeOff, Lock, AlertCircle } from "lucide-react";

type PasswordInputProps = {
  id: string;
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  onBlur?: () => void;
  autoComplete: "current-password" | "new-password";
  placeholder?: string;
  minLength?: number;
  required?: boolean;
  enterKeyHint?: "next" | "done";
  error?: string;
  hintId?: string;
  childrenBelow?: React.ReactNode;
};

export function PasswordInput({
  id,
  name,
  label,
  value,
  onChange,
  onBlur,
  autoComplete,
  placeholder = "Nhập mật khẩu",
  minLength,
  required = true,
  enterKeyHint = "done",
  error,
  hintId,
  childrenBelow,
}: PasswordInputProps) {
  const [visible, setVisible] = useState(false);
  const errorId = `${id}-error`;
  const toggleWarnId = `${id}-toggle-warn`;
  const describedBy = [hintId, error ? errorId : undefined].filter(Boolean).join(" ") || undefined;

  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-[0.8125rem] font-medium text-[#CBD5E1]">
        {label}
      </label>
      <div className="relative">
        <Lock
          className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#64748B]"
          aria-hidden="true"
        />
        <input
          id={id}
          name={name}
          type={visible ? "text" : "password"}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onBlur={onBlur}
          autoComplete={autoComplete}
          placeholder={placeholder}
          minLength={minLength}
          required={required}
          enterKeyHint={enterKeyHint}
          aria-invalid={error ? "true" : "false"}
          aria-describedby={describedBy}
          data-error={errorId}
          className={`auth-input pl-10 pr-12 placeholder:text-[#64748B] ${error ? "user-invalid-fallback" : ""}`}
        />
        <button
          type="button"
          onClick={() => setVisible((prev) => !prev)}
          aria-pressed={visible}
          aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
          aria-describedby={toggleWarnId}
          className="absolute right-1.5 top-1/2 flex h-9 w-9 -translate-y-1/2 cursor-pointer items-center justify-center rounded-lg text-[#94A3B8] transition-colors hover:bg-white/5 hover:text-white"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
        <span id={toggleWarnId} className="visually-hidden">
          Cảnh báo: thao tác này sẽ hiển thị mật khẩu của bạn trên màn hình.
        </span>
      </div>
      {childrenBelow}
      {error && (
        <p id={errorId} className="auth-input-error-msg flex items-start gap-1.5 pt-0.5">
          <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" aria-hidden="true" />
          <span>{error}</span>
        </p>
      )}
    </div>
  );
}
