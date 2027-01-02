import { beforeEach, describe, it } from "node:test";
import assert from "node:assert/strict";
import { evaluatePasswordStrength } from "../passwordStrength.ts";
import {
  __resetDemoStoreForTests,
  confirmPasswordReset,
  getSession,
  isValidVietnamesePhone,
  requestPasswordReset,
  resendVerificationEmail,
  signInWithEmail,
  signInWithGoogle,
  signOut,
  signUpWithEmail,
  verifyEmail,
} from "../auth.ts";

describe("evaluatePasswordStrength", () => {
  it("handles empty password", () => {
    const res = evaluatePasswordStrength("");
    assert.equal(res.score, 0);
    assert.equal(res.label, "");
  });

  it("scores weak, medium, good, and strong passwords with exact Soft Dark Studio colors", () => {
    const weak = evaluatePasswordStrength("abc");
    assert.equal(weak.score, 1);
    assert.equal(weak.label, "Yếu");
    assert.equal(weak.barColorClass, "bg-[#EF4444]");

    const med = evaluatePasswordStrength("Abcdefgh");
    assert.equal(med.score, 2);
    assert.equal(med.label, "Trung bình");
    assert.equal(med.barColorClass, "bg-[#FF6B2C]");

    const good = evaluatePasswordStrength("Abcdefg1");
    assert.equal(good.score, 3);
    assert.equal(good.label, "Khá");
    assert.equal(good.barColorClass, "bg-[#FACC15]");

    const strong = evaluatePasswordStrength("Abcdefg1!");
    assert.equal(strong.score, 4);
    assert.equal(strong.label, "Mạnh");
    assert.equal(strong.barColorClass, "bg-[#10B981]");

    assert.equal(evaluatePasswordStrength("MatKhauDai123").score, 4);
  });

  it("accepts Unicode characters without breaking", () => {
    const res = evaluatePasswordStrength("MậtKhẩu123!");
    assert.equal(res.score, 4);
    assert.equal(res.label, "Mạnh");
  });
});

describe("isValidVietnamesePhone", () => {
  it("allows empty string because Zalo phone is optional", () => {
    assert.equal(isValidVietnamesePhone(""), true);
    assert.equal(isValidVietnamesePhone("   "), true);
  });

  it("accepts valid 03/05/07/08/09 prefixes with 10 digits", () => {
    assert.equal(isValidVietnamesePhone("0901234567"), true);
    assert.equal(isValidVietnamesePhone("038 123 4567"), true);
    assert.equal(isValidVietnamesePhone("058-123-4567"), true);
    assert.equal(isValidVietnamesePhone("077.123.4567"), true);
    assert.equal(isValidVietnamesePhone("0861234567"), true);
  });

  it("rejects invalid prefixes or wrong length", () => {
    assert.equal(isValidVietnamesePhone("0123456789"), false);
    assert.equal(isValidVietnamesePhone("0281234567"), false);
    assert.equal(isValidVietnamesePhone("09012345"), false);
    assert.equal(isValidVietnamesePhone("09012345678"), false);
    assert.equal(isValidVietnamesePhone("abc"), false);
  });
});

describe("auth local demo flow", () => {
  beforeEach(() => {
    __resetDemoStoreForTests();
  });

  it("rejects invalid Zalo prefix and short fullName", async () => {
    const shortName = await signUpWithEmail({
      fullName: "A",
      email: "a@gmail.com",
      password: "Password123!",
    });
    assert.equal(shortName.ok, false);

    const badPhone = await signUpWithEmail({
      fullName: "Nguyễn A",
      email: "a@gmail.com",
      zaloPhone: "0123456789",
      password: "Password123!",
    });
    assert.equal(badPhone.ok, false);
  });

  it("runs register -> block unverified login -> resend -> verify -> Free plan -> logout -> login", async () => {
    const signup = await signUpWithEmail({
      fullName: "Nguyễn Văn A",
      email: "  TestUser@Gmail.com ",
      zaloPhone: "090 123 4567",
      password: "Password123!",
    });
    assert.equal(signup.ok, true);
    assert.equal(signup.requiresEmailVerification, true);
    assert.ok(signup.demoCode && signup.demoCode.length === 6);

    const dup = await signUpWithEmail({
      fullName: "Another",
      email: "testuser@gmail.com",
      password: "Password123!",
    });
    assert.equal(dup.ok, false);
    assert.equal(dup.code, "USER_EXISTS");

    const blocked = await signInWithEmail({
      email: "testuser@gmail.com",
      password: "Password123!",
    });
    assert.equal(blocked.ok, false);
    assert.equal(blocked.code, "EMAIL_NOT_VERIFIED");

    const resent = await resendVerificationEmail("testuser@gmail.com");
    assert.equal(resent.ok, true);
    assert.ok(resent.demoCode);

    const badVerify = await verifyEmail({ email: "testuser@gmail.com", code: "000000" });
    assert.equal(badVerify.ok, false);
    assert.equal(badVerify.code, "INVALID_CODE");

    const verified = await verifyEmail({ email: "testuser@gmail.com", code: resent.demoCode! });
    assert.equal(verified.ok, true);
    assert.equal(verified.session?.user.plan, "Free");
    assert.equal(verified.session?.user.emailVerified, true);
    assert.equal(verified.session?.user.zaloPhone, "0901234567");
    assert.equal(getSession()?.user.email, "testuser@gmail.com");

    await signOut();
    assert.equal(getSession(), null);

    const login = await signInWithEmail({
      email: "testuser@gmail.com",
      password: "Password123!",
    });
    assert.equal(login.ok, true);
    assert.equal(getSession()?.user.fullName, "Nguyễn Văn A");
  });

  it("supports forgot password -> reset password -> login with new password", async () => {
    const signup = await signUpWithEmail({
      fullName: "Trần B",
      email: "tranb@gmail.com",
      password: "OldPassword1!",
    });
    await verifyEmail({ email: "tranb@gmail.com", code: signup.demoCode! });
    await signOut();

    const unknownReset = await requestPasswordReset("nobody@example.com");
    assert.equal(unknownReset.ok, true);

    const resetReq = await requestPasswordReset("tranb@gmail.com");
    assert.equal(resetReq.ok, true);

    const updated = await confirmPasswordReset({
      email: "tranb@gmail.com",
      newPassword: "NewPassword9@",
    });
    assert.equal(updated.ok, true);

    const oldLogin = await signInWithEmail({
      email: "tranb@gmail.com",
      password: "OldPassword1!",
    });
    assert.equal(oldLogin.ok, false);

    const newLogin = await signInWithEmail({
      email: "tranb@gmail.com",
      password: "NewPassword9@",
    });
    assert.equal(newLogin.ok, true);
  });

  it("creates Free plan session on Google demo sign-in", async () => {
    const res = await signInWithGoogle("register");
    assert.equal(res.ok, true);
    assert.equal(res.session?.user.provider, "google");
    assert.equal(res.session?.user.plan, "Free");
    assert.equal(res.session?.user.emailVerified, true);
  });
});
