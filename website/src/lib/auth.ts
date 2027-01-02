// shortcut: local demo auth fallback when API/Supabase env vars are unset; migrate to @supabase/ssr cookies or NestJS JWT httpOnly cookie in P3

export type AuthProvider = "email" | "google";

export type AuthUser = {
  id: string;
  email: string;
  fullName: string;
  zaloPhone?: string;
  provider: AuthProvider;
  emailVerified: boolean;
  plan: "Free" | "Creator" | "Studio";
  giftedSkill: string;
  createdAt: string;
};

export type AuthSession = {
  user: AuthUser;
  accessToken: string;
  mode: "api" | "supabase" | "demo";
  createdAt: string;
};

export type AuthResult = {
  ok: boolean;
  session?: AuthSession;
  error?: string;
  code?: "EMAIL_NOT_VERIFIED" | "INVALID_CREDENTIALS" | "USER_EXISTS" | "INVALID_CODE" | "UNKNOWN";
};

export type SignUpResult = {
  ok: boolean;
  requiresEmailVerification?: boolean;
  demoCode?: string;
  error?: string;
  code?: "USER_EXISTS" | "UNKNOWN";
};

type DemoUserRecord = {
  id: string;
  email: string;
  fullName: string;
  zaloPhone?: string;
  passwordHash: string;
  provider: AuthProvider;
  emailVerified: boolean;
  verificationCode?: string;
  resetPending?: boolean;
  plan: "Free" | "Creator" | "Studio";
  giftedSkill: string;
  createdAt: string;
};

const USERS_KEY = "catclip_demo_users";
const SESSION_KEY = "catclip_demo_session";
const GIFTED_SKILL_NAME = "Hoạt hình Shorts 9:16";
const VN_PHONE_RE = /^0(3|5|7|8|9)\d{8}$/;

// In-memory fallback so unit tests run cleanly in Node without DOM storage.
const memoryStore = new Map<string, string>();

/**
 * Validates an optional Vietnamese mobile number (prefixes 03/05/07/08/09, 10 digits).
 * Empty string is considered valid because Zalo phone is optional.
 */
export function isValidVietnamesePhone(phone: string): boolean {
  const cleaned = phone.replace(/[\s.-]+/g, "");
  if (!cleaned) return true;
  return VN_PHONE_RE.test(cleaned);
}

function hasBrowserStorage(): boolean {
  return typeof window !== "undefined" && typeof window.localStorage !== "undefined";
}

function readStorage(key: string, preferSession = false): string | null {
  if (!hasBrowserStorage()) {
    return memoryStore.get(key) ?? null;
  }
  try {
    if (preferSession) {
      return window.sessionStorage.getItem(key) ?? window.localStorage.getItem(key);
    }
    return window.localStorage.getItem(key) ?? window.sessionStorage.getItem(key);
  } catch {
    return memoryStore.get(key) ?? null;
  }
}

function writeStorage(key: string, value: string, persistent = true): void {
  if (!hasBrowserStorage()) {
    memoryStore.set(key, value);
    return;
  }
  try {
    if (persistent) {
      window.localStorage.setItem(key, value);
      window.sessionStorage.removeItem(key);
    } else {
      window.sessionStorage.setItem(key, value);
      window.localStorage.removeItem(key);
    }
  } catch {
    memoryStore.set(key, value);
  }
}

function removeStorage(key: string): void {
  if (!hasBrowserStorage()) {
    memoryStore.delete(key);
    return;
  }
  try {
    window.localStorage.removeItem(key);
    window.sessionStorage.removeItem(key);
  } catch {
    memoryStore.delete(key);
  }
}

function normalizeEmail(email: string): string {
  return email.trim().toLowerCase();
}

function hashDemoPassword(password: string): string {
  let h = 2166136261;
  for (let i = 0; i < password.length; i++) {
    h ^= password.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return `demo_${(h >>> 0).toString(16)}`;
}

function generateDemoCode(): string {
  return String(100000 + Math.floor(Math.random() * 900000));
}

function createId(prefix: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}_${crypto.randomUUID().slice(0, 8)}`;
  }
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 6)}`;
}

function getDemoUsers(): DemoUserRecord[] {
  const raw = readStorage(USERS_KEY);
  if (!raw) return [];
  try {
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as DemoUserRecord[]) : [];
  } catch {
    return [];
  }
}

function saveDemoUsers(users: DemoUserRecord[]): void {
  writeStorage(USERS_KEY, JSON.stringify(users), true);
}

function toPublicUser(record: DemoUserRecord): AuthUser {
  return {
    id: record.id,
    email: record.email,
    fullName: record.fullName,
    zaloPhone: record.zaloPhone,
    provider: record.provider,
    emailVerified: record.emailVerified,
    plan: record.plan,
    giftedSkill: record.giftedSkill,
    createdAt: record.createdAt,
  };
}

function persistSession(
  user: AuthUser,
  remember: boolean,
  mode: "api" | "supabase" | "demo",
  accessToken?: string
): AuthSession {
  const session: AuthSession = {
    user,
    accessToken: accessToken || createId("tok"),
    mode,
    createdAt: new Date().toISOString(),
  };
  writeStorage(SESSION_KEY, JSON.stringify(session), remember);
  return session;
}

function getApiBaseUrl(): string | null {
  const base = process.env.NEXT_PUBLIC_API_BASE_URL?.trim();
  return base ? base.replace(/\/$/, "") : null;
}

function getSupabaseConfig(): { url: string; anonKey: string } | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL?.trim();
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY?.trim();
  if (!url || !anonKey) return null;
  return { url: url.replace(/\/$/, ""), anonKey };
}

export function isSupabaseConfigured(): boolean {
  return getSupabaseConfig() !== null;
}

export function isRemoteAuthConfigured(): boolean {
  return getApiBaseUrl() !== null || getSupabaseConfig() !== null;
}

export function getSession(): AuthSession | null {
  const raw = readStorage(SESSION_KEY, true);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthSession;
  } catch {
    return null;
  }
}

export async function signInWithEmail({
  email,
  password,
  remember = true,
}: {
  email: string;
  password: string;
  remember?: boolean;
}): Promise<AuthResult> {
  const cleanEmail = normalizeEmail(email);
  if (!cleanEmail || !password) {
    return { ok: false, error: "Vui lòng nhập đầy đủ email và mật khẩu.", code: "INVALID_CREDENTIALS" };
  }

  // NestJS Business API hook (POST /api/auth/login)
  const apiBase = getApiBaseUrl();
  if (apiBase) {
    try {
      const res = await fetch(`${apiBase}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: cleanEmail, password, remember }),
      });
      const data = (await res.json().catch(() => ({}))) as {
        accessToken?: string;
        user?: AuthUser;
        message?: string;
        code?: AuthResult["code"];
      };
      if (!res.ok || !data.user || !data.accessToken) {
        return {
          ok: false,
          error: data.message || "Email hoặc mật khẩu không đúng.",
          code: data.code || "INVALID_CREDENTIALS",
        };
      }
      return { ok: true, session: persistSession(data.user, remember, "api", data.accessToken) };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ đăng nhập. Vui lòng thử lại.", code: "UNKNOWN" };
    }
  }

  const supabase = getSupabaseConfig();
  if (supabase) {
    try {
      const res = await fetch(`${supabase.url}/auth/v1/token?grant_type=password`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
        },
        body: JSON.stringify({ email: cleanEmail, password }),
      });
      const data = (await res.json().catch(() => ({}))) as {
        access_token?: string;
        error_description?: string;
        msg?: string;
        user?: { id: string; email?: string; email_confirmed_at?: string; user_metadata?: { full_name?: string; zalo_phone?: string } };
      };
      if (!res.ok || !data.user || !data.access_token) {
        const msg = data.error_description || data.msg || "Email hoặc mật khẩu không đúng.";
        const notVerified = /confirm/i.test(msg);
        return {
          ok: false,
          error: notVerified
            ? "Email của bạn chưa được xác thực. Vui lòng kiểm tra hộp thư trước khi đăng nhập."
            : msg,
          code: notVerified ? "EMAIL_NOT_VERIFIED" : "INVALID_CREDENTIALS",
        };
      }
      const user: AuthUser = {
        id: data.user.id,
        email: data.user.email || cleanEmail,
        fullName: data.user.user_metadata?.full_name || cleanEmail.split("@")[0],
        zaloPhone: data.user.user_metadata?.zalo_phone,
        provider: "email",
        emailVerified: Boolean(data.user.email_confirmed_at),
        plan: "Free",
        giftedSkill: GIFTED_SKILL_NAME,
        createdAt: new Date().toISOString(),
      };
      return { ok: true, session: persistSession(user, remember, "supabase", data.access_token) };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ xác thực. Vui lòng thử lại.", code: "UNKNOWN" };
    }
  }

  const users = getDemoUsers();
  const record = users.find((u) => u.email === cleanEmail);
  if (!record || record.passwordHash !== hashDemoPassword(password)) {
    return { ok: false, error: "Email hoặc mật khẩu không chính xác.", code: "INVALID_CREDENTIALS" };
  }
  if (!record.emailVerified) {
    return {
      ok: false,
      error: "Tài khoản chưa xác thực email. Vui lòng hoàn tất bước xác thực trước khi đăng nhập.",
      code: "EMAIL_NOT_VERIFIED",
    };
  }
  return { ok: true, session: persistSession(toPublicUser(record), remember, "demo") };
}

export async function signInWithGoogle(mode: "login" | "register"): Promise<AuthResult> {
  const supabase = getSupabaseConfig();
  if (supabase && typeof window !== "undefined") {
    const redirectTo = `${window.location.origin}/dashboard`;
    const params = new URLSearchParams({
      provider: "google",
      redirect_to: redirectTo,
      scopes: "openid email profile",
    });
    window.location.assign(`${supabase.url}/auth/v1/authorize?${params.toString()}`);
    return { ok: true };
  }

  const demoEmail = mode === "register" ? "google.creator@catclip.demo" : "demo.google@catclip.demo";
  const users = getDemoUsers();
  let record = users.find((u) => u.email === demoEmail);
  if (!record) {
    record = {
      id: createId("usr"),
      email: demoEmail,
      fullName: "Creator Google (Demo)",
      passwordHash: "",
      provider: "google",
      emailVerified: true,
      plan: "Free",
      giftedSkill: GIFTED_SKILL_NAME,
      createdAt: new Date().toISOString(),
    };
    users.push(record);
    saveDemoUsers(users);
  }
  return { ok: true, session: persistSession(toPublicUser(record), true, "demo") };
}

export async function signUpWithEmail({
  fullName,
  email,
  zaloPhone,
  password,
}: {
  fullName: string;
  email: string;
  zaloPhone?: string;
  password: string;
}): Promise<SignUpResult> {
  const cleanEmail = normalizeEmail(email);
  const cleanName = fullName.trim();
  const cleanPhone = zaloPhone?.replace(/[\s.-]+/g, "") || undefined;

  if (cleanName.length < 2 || !cleanEmail || password.length < 8) {
    return { ok: false, error: "Vui lòng điền họ tên (tối thiểu 2 ký tự), email hợp lệ và mật khẩu từ 8 ký tự trở lên." };
  }
  if (cleanPhone && !isValidVietnamesePhone(cleanPhone)) {
    return { ok: false, error: "Số Zalo chưa đúng định dạng Việt Nam (đầu số 03/05/07/08/09, gồm 10 số)." };
  }

  // NestJS Business API hook (POST /api/auth/register)
  const apiBase = getApiBaseUrl();
  if (apiBase) {
    try {
      const res = await fetch(`${apiBase}/api/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fullName: cleanName, email: cleanEmail, zaloPhone: cleanPhone, password }),
      });
      const data = (await res.json().catch(() => ({}))) as {
        requiresEmailVerification?: boolean;
        message?: string;
        code?: SignUpResult["code"];
      };
      if (!res.ok) {
        return {
          ok: false,
          error: data.message || "Không thể tạo tài khoản. Vui lòng thử lại.",
          code: data.code || "UNKNOWN",
        };
      }
      return { ok: true, requiresEmailVerification: data.requiresEmailVerification ?? true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ đăng ký. Vui lòng thử lại.", code: "UNKNOWN" };
    }
  }

  const supabase = getSupabaseConfig();
  if (supabase) {
    try {
      const res = await fetch(`${supabase.url}/auth/v1/signup`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
        },
        body: JSON.stringify({
          email: cleanEmail,
          password,
          data: { full_name: cleanName, zalo_phone: cleanPhone },
        }),
      });
      const data = (await res.json().catch(() => ({}))) as { msg?: string; error_description?: string };
      if (!res.ok) {
        return {
          ok: false,
          error: data.error_description || data.msg || "Không thể tạo tài khoản. Vui lòng thử lại.",
          code: "UNKNOWN",
        };
      }
      return { ok: true, requiresEmailVerification: true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ đăng ký. Vui lòng thử lại.", code: "UNKNOWN" };
    }
  }

  const users = getDemoUsers();
  if (users.some((u) => u.email === cleanEmail)) {
    return {
      ok: false,
      error: "Email này đã được đăng ký. Vui lòng đăng nhập hoặc khôi phục mật khẩu.",
      code: "USER_EXISTS",
    };
  }

  const demoCode = generateDemoCode();
  const newUser: DemoUserRecord = {
    id: createId("usr"),
    email: cleanEmail,
    fullName: cleanName,
    zaloPhone: cleanPhone,
    passwordHash: hashDemoPassword(password),
    provider: "email",
    emailVerified: false,
    verificationCode: demoCode,
    plan: "Free",
    giftedSkill: GIFTED_SKILL_NAME,
    createdAt: new Date().toISOString(),
  };
  users.push(newUser);
  saveDemoUsers(users);
  return { ok: true, requiresEmailVerification: true, demoCode };
}

export async function verifyEmail({
  email,
  code,
}: {
  email: string;
  code: string;
}): Promise<AuthResult> {
  const cleanEmail = normalizeEmail(email);
  const cleanCode = code.trim();

  const supabase = getSupabaseConfig();
  if (supabase) {
    try {
      const res = await fetch(`${supabase.url}/auth/v1/verify`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
        },
        body: JSON.stringify({ email: cleanEmail, token: cleanCode, type: "signup" }),
      });
      const data = (await res.json().catch(() => ({}))) as {
        access_token?: string;
        msg?: string;
        user?: { id: string; email?: string; user_metadata?: { full_name?: string; zalo_phone?: string } };
      };
      if (!res.ok || !data.user || !data.access_token) {
        return { ok: false, error: data.msg || "Mã xác thực không đúng hoặc đã hết hạn.", code: "INVALID_CODE" };
      }
      const session = persistSession(
        {
          id: data.user.id,
          email: data.user.email || cleanEmail,
          fullName: data.user.user_metadata?.full_name || cleanEmail.split("@")[0],
          zaloPhone: data.user.user_metadata?.zalo_phone,
          provider: "email",
          emailVerified: true,
          plan: "Free",
          giftedSkill: GIFTED_SKILL_NAME,
          createdAt: new Date().toISOString(),
        },
        true,
        "supabase",
        data.access_token
      );
      return { ok: true, session };
    } catch {
      return { ok: false, error: "Không thể xác thực email lúc này.", code: "UNKNOWN" };
    }
  }

  const users = getDemoUsers();
  const record = users.find((u) => u.email === cleanEmail);
  if (!record) {
    return { ok: false, error: "Không tìm thấy tài khoản tương ứng với email này.", code: "INVALID_CODE" };
  }
  if (!cleanCode || record.verificationCode !== cleanCode) {
    return { ok: false, error: "Mã xác thực 6 chữ số chưa chính xác.", code: "INVALID_CODE" };
  }
  record.emailVerified = true;
  record.verificationCode = undefined;
  saveDemoUsers(users);

  return { ok: true, session: persistSession(toPublicUser(record), true, "demo") };
}

export async function resendVerificationEmail(
  email: string
): Promise<{ ok: boolean; demoCode?: string; error?: string }> {
  const cleanEmail = normalizeEmail(email);
  const supabase = getSupabaseConfig();
  if (supabase) {
    try {
      const res = await fetch(`${supabase.url}/auth/v1/resend`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
        },
        body: JSON.stringify({ type: "signup", email: cleanEmail }),
      });
      if (!res.ok) {
        return { ok: false, error: "Không thể gửi lại email xác thực. Vui lòng thử lại sau." };
      }
      return { ok: true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ." };
    }
  }

  const users = getDemoUsers();
  const record = users.find((u) => u.email === cleanEmail);
  if (!record) {
    return { ok: false, error: "Không tìm thấy email đăng ký." };
  }
  const demoCode = generateDemoCode();
  record.verificationCode = demoCode;
  saveDemoUsers(users);
  return { ok: true, demoCode };
}

export async function requestPasswordReset(email: string): Promise<{ ok: boolean; error?: string }> {
  const cleanEmail = normalizeEmail(email);
  if (!cleanEmail) {
    return { ok: false, error: "Vui lòng nhập địa chỉ email hợp lệ." };
  }

  // NestJS Business API hook (POST /api/auth/forgot-password)
  const apiBase = getApiBaseUrl();
  if (apiBase) {
    try {
      const res = await fetch(`${apiBase}/api/auth/forgot-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: cleanEmail }),
      });
      if (!res.ok) {
        const data = (await res.json().catch(() => ({}))) as { message?: string };
        return { ok: false, error: data.message || "Không thể gửi liên kết khôi phục. Vui lòng thử lại sau." };
      }
      return { ok: true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ email." };
    }
  }

  const supabase = getSupabaseConfig();
  if (supabase) {
    try {
      const redirectTo =
        typeof window !== "undefined" ? `${window.location.origin}/forgot-password?mode=reset` : undefined;
      const res = await fetch(`${supabase.url}/auth/v1/recover`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
        },
        body: JSON.stringify({ email: cleanEmail, ...(redirectTo ? { redirect_to: redirectTo } : {}) }),
      });
      if (!res.ok) {
        return { ok: false, error: "Không thể gửi liên kết khôi phục. Vui lòng thử lại sau." };
      }
      return { ok: true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ email." };
    }
  }

  const users = getDemoUsers();
  const record = users.find((u) => u.email === cleanEmail);
  if (record) {
    record.resetPending = true;
    saveDemoUsers(users);
  }
  return { ok: true };
}

export async function confirmPasswordReset({
  email,
  newPassword,
}: {
  email: string;
  newPassword: string;
}): Promise<{ ok: boolean; error?: string }> {
  const cleanEmail = normalizeEmail(email);
  if (newPassword.length < 8) {
    return { ok: false, error: "Mật khẩu mới cần ít nhất 8 ký tự." };
  }

  const supabase = getSupabaseConfig();
  if (supabase) {
    const session = getSession();
    if (!session?.accessToken) {
      return { ok: false, error: "Liên kết đặt lại mật khẩu đã hết hạn. Vui lòng yêu cầu lại." };
    }
    try {
      const res = await fetch(`${supabase.url}/auth/v1/user`, {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
          apikey: supabase.anonKey,
          Authorization: `Bearer ${session.accessToken}`,
        },
        body: JSON.stringify({ password: newPassword }),
      });
      if (!res.ok) {
        return { ok: false, error: "Không thể cập nhật mật khẩu. Vui lòng thử lại." };
      }
      return { ok: true };
    } catch {
      return { ok: false, error: "Không thể kết nối máy chủ xác thực." };
    }
  }

  const users = getDemoUsers();
  const record = users.find((u) => u.email === cleanEmail);
  if (!record) {
    return { ok: false, error: "Không tìm thấy tài khoản trong chế độ Demo. Vui lòng đăng ký trước." };
  }
  record.passwordHash = hashDemoPassword(newPassword);
  record.resetPending = false;
  record.emailVerified = true;
  saveDemoUsers(users);
  return { ok: true };
}

export async function signOut(): Promise<void> {
  const supabase = getSupabaseConfig();
  const session = getSession();
  if (supabase && session?.accessToken && session.mode === "supabase") {
    try {
      await fetch(`${supabase.url}/auth/v1/logout`, {
        method: "POST",
        headers: {
          apikey: supabase.anonKey,
          Authorization: `Bearer ${session.accessToken}`,
        },
      });
    } catch {
      // Clear local session regardless of network outcome.
    }
  }
  removeStorage(SESSION_KEY);
}

/** Test-only helper to isolate in-memory demo store between test cases. */
export function __resetDemoStoreForTests(): void {
  memoryStore.clear();
  if (hasBrowserStorage()) {
    removeStorage(USERS_KEY);
    removeStorage(SESSION_KEY);
  }
}
