"use client";

import { useCallback, useEffect, useRef, useState } from "react";

type ErrorMap<K extends string> = Partial<Record<K, string>>;

/**
 * Implements Modern Web Guidance "validate-input-after-interaction" and
 * "accessible-error-announcement":
 * - Errors stay hidden until blur (after user edited) or form submit.
 * - While invalid, aria-invalid="true" and aria-describedby references the error ID.
 * - A single polite live region announces new blur errors after a brief delay so
 *   screen readers finish announcing the next focused control.
 * - On failed submit, focus moves to the first invalid control.
 */
export function useAccessibleFormValidation<K extends string>(
  validate: () => ErrorMap<K>,
  fieldIds: Record<K, string>
) {
  const [touched, setTouched] = useState<Partial<Record<K, boolean>>>({});
  const [submitted, setSubmitted] = useState(false);
  const [liveMessage, setLiveMessage] = useState("");
  const announceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return () => {
      if (announceTimerRef.current) clearTimeout(announceTimerRef.current);
    };
  }, []);

  const allErrors = validate();

  const getFieldError = useCallback(
    (field: K): string | undefined => {
      if (!submitted && !touched[field]) return undefined;
      return allErrors[field];
    },
    [allErrors, submitted, touched]
  );

  const announce = useCallback((message: string) => {
    if (announceTimerRef.current) clearTimeout(announceTimerRef.current);
    setLiveMessage("");
    announceTimerRef.current = setTimeout(() => {
      setLiveMessage(message);
    }, 400);
  }, []);

  const handleBlur = useCallback(
    (field: K) => {
      setTouched((prev) => ({ ...prev, [field]: true }));
      const nextErrors = validate();
      if (nextErrors[field]) {
        announce(nextErrors[field]!);
      } else {
        setLiveMessage("");
      }
    },
    [announce, validate]
  );

  const validateBeforeSubmit = useCallback((): boolean => {
    setSubmitted(true);
    const nextErrors = validate();
    const firstKey = (Object.keys(fieldIds) as K[]).find((k) => Boolean(nextErrors[k]));
    if (firstKey) {
      const target = document.getElementById(fieldIds[firstKey]);
      if (target) target.focus();
      return false;
    }
    return true;
  }, [fieldIds, validate]);

  const resetValidation = useCallback(() => {
    setTouched({});
    setSubmitted(false);
    setLiveMessage("");
  }, []);

  return {
    getFieldError,
    handleBlur,
    validateBeforeSubmit,
    resetValidation,
    liveMessage,
  };
}
