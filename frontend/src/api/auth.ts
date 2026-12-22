import type { ActiveSessionPayload } from "./sessions";

export type NativeLanguage = "unspecified" | "italian" | "generic";

export interface AuthStatus {
  registered: boolean;
  unlocked: boolean;
  native_language: NativeLanguage;
  keep_data: boolean;
  reset_pin_configured: boolean;
}

export interface AuthUnlockResult extends AuthStatus {
  pin_reset: boolean;
}

export interface UserSettings {
  native_language: NativeLanguage;
  keep_data: boolean;
}

function extractApiError(data: unknown, fallback: string): string {
  if (data && typeof data === "object" && "detail" in data) {
    const detail = (data as { detail?: unknown }).detail;
    if (detail && typeof detail === "object" && "message" in detail) {
      const msg = String((detail as { message?: unknown }).message ?? "");
      const tip = "tip" in detail ? String((detail as { tip?: unknown }).tip ?? "") : "";
      return tip ? `${msg} ${tip}` : msg;
    }
    if (typeof detail === "string" && detail) {
      return detail;
    }
  }
  return fallback;
}

export async function fetchAuthStatus(): Promise<AuthStatus | null> {
  try {
    const res = await fetch("/api/auth/status", { credentials: "include" });
    if (!res.ok) {
      return null;
    }
    const data = (await res.json()) as Partial<AuthStatus>;
    if (typeof data?.registered !== "boolean" || typeof data?.unlocked !== "boolean") {
      return null;
    }
    return data as AuthStatus;
  } catch {
    return null;
  }
}

export async function setupAuth(payload: {
  pin: string;
  native_language: "italian" | "generic";
  keep_data: boolean;
}): Promise<AuthStatus> {
  const res = await fetch("/api/auth/setup", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Could not complete setup."));
  }
  return data as AuthStatus;
}

export async function unlockAuth(pin: string): Promise<AuthUnlockResult> {
  const res = await fetch("/api/auth/unlock", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Incorrect PIN."));
  }
  return data as AuthUnlockResult;
}

export async function resetPinWithEnv(payload: {
  reset_pin: string;
  new_pin: string;
}): Promise<AuthUnlockResult> {
  const res = await fetch("/api/auth/reset-pin", {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Could not reset PIN."));
  }
  return data as AuthUnlockResult;
}

export async function lockAuth(): Promise<AuthStatus> {
  const res = await fetch("/api/auth/lock", {
    method: "POST",
    credentials: "include",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Could not lock app."));
  }
  return data as AuthStatus;
}

export async function fetchUserSettings(): Promise<UserSettings | null> {
  try {
    const res = await fetch("/api/user/settings", { credentials: "include" });
    if (!res.ok) {
      return null;
    }
    const data = (await res.json()) as Partial<UserSettings>;
    if (typeof data?.keep_data !== "boolean" || typeof data?.native_language !== "string") {
      return null;
    }
    return data as UserSettings;
  } catch {
    return null;
  }
}

export async function updateUserSettings(
  payload: Partial<UserSettings>
): Promise<UserSettings> {
  const res = await fetch("/api/user/settings", {
    method: "PATCH",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Could not update settings."));
  }
  return data as UserSettings;
}

export async function deleteAllPersonalData(): Promise<ActiveSessionPayload> {
  const res = await fetch("/api/user/delete-data", {
    method: "POST",
    credentials: "include",
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, "Could not delete personal data."));
  }
  return data as ActiveSessionPayload;
}
