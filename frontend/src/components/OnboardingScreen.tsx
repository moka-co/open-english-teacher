import React, { useState } from "react";
import { setupAuth, type AuthStatus } from "../api/auth";

interface OnboardingScreenProps {
  onComplete: (status: AuthStatus) => void;
}

export function OnboardingScreen({ onComplete }: OnboardingScreenProps) {
  const [pin, setPin] = useState("");
  const [confirmPin, setConfirmPin] = useState("");
  const [nativeLanguage, setNativeLanguage] = useState<"italian" | "generic">("italian");
  const [keepData, setKeepData] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    const trimmed = pin.trim();
    if (trimmed.length < 4 || trimmed.length > 64) {
      setError("Choose a PIN between 4 and 64 characters.");
      return;
    }
    if (trimmed !== confirmPin.trim()) {
      setError("PINs do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const status = await setupAuth({
        pin: trimmed,
        native_language: nativeLanguage,
        keep_data: keepData,
      });
      onComplete(status);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete setup.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-sm p-6 space-y-5">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-slate-900">Welcome to Open English Teacher</h1>
          <p className="text-sm text-slate-600">
            Set a local PIN and your preferences to start practising British English (B2 First).
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1">
            <label htmlFor="setup-pin" className="block text-sm font-medium text-slate-700">
              Create PIN
            </label>
            <input
              id="setup-pin"
              type="password"
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              placeholder="4 to 64 characters"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="setup-confirm-pin" className="block text-sm font-medium text-slate-700">
              Confirm PIN
            </label>
            <input
              id="setup-confirm-pin"
              type="password"
              value={confirmPin}
              onChange={(e) => setConfirmPin(e.target.value)}
              placeholder="Re-enter your PIN"
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            />
          </div>

          <div className="space-y-1">
            <label htmlFor="setup-native-language" className="block text-sm font-medium text-slate-700">
              Native language
            </label>
            <select
              id="setup-native-language"
              value={nativeLanguage}
              onChange={(e) => setNativeLanguage(e.target.value as "italian" | "generic")}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="italian">Italian</option>
              <option value="generic">Generic</option>
            </select>
          </div>

          <div className="space-y-1">
            <label htmlFor="setup-keep-data" className="block text-sm font-medium text-slate-700">
              Keep my data
            </label>
            <select
              id="setup-keep-data"
              value={keepData ? "yes" : "no"}
              onChange={(e) => setKeepData(e.target.value === "yes")}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
            >
              <option value="yes">Yes — keep transcripts and recordings</option>
              <option value="no">No — delete transcripts and recordings when a session ends</option>
            </select>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {submitting ? "Saving..." : "Start learning"}
          </button>
        </form>
      </div>
    </div>
  );
}
