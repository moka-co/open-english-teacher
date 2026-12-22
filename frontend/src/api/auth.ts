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

async function requestJson<T>(url: string, fallback: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    credentials: "include",
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(extractApiError(data, fallback));
  }
  return data as T;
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

export const setupAuth = (payload: {
  pin: string;
  native_language: "italian" | "generic";
  keep_data: boolean;
}) =>
  requestJson<AuthStatus>("/api/auth/setup", "Could not complete setup.", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const unlockAuth = (pin: string) =>
  requestJson<AuthUnlockResult>("/api/auth/unlock", "Incorrect PIN.", {
    method: "POST",
    body: JSON.stringify({ pin }),
  });

export const resetPinWithEnv = (payload: { reset_pin: string; new_pin: string }) =>
  requestJson<AuthUnlockResult>("/api/auth/reset-pin", "Could not reset PIN.", {
    method: "POST",
    body: JSON.stringify(payload),
  });

export const lockAuth = () =>
  requestJson<AuthStatus>("/api/auth/lock", "Could not lock app.", { method: "POST" });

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

export const updateUserSettings = (payload: Partial<UserSettings>) =>
  requestJson<UserSettings>("/api/user/settings", "Could not update settings.", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

export const deleteAllPersonalData = () =>
  requestJson<ActiveSessionPayload>(
    "/api/user/delete-data",
    "Could not delete personal data.",
    { method: "POST" },
  );
