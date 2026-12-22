import React, { useState } from "react";
import { resetPinWithEnv, unlockAuth, type AuthUnlockResult } from "../api/auth";

interface PinUnlockScreenProps {
  onUnlock: (result: AuthUnlockResult) => void;
  resetPinConfigured?: boolean;
}

export function PinUnlockScreen({
  onUnlock,
  resetPinConfigured = false,
}: PinUnlockScreenProps) {
  const [pin, setPin] = useState("");
  const [resetMode, setResetMode] = useState(false);
  const [resetPinInput, setResetPinInput] = useState("");
  const [newPin, setNewPin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleUnlock(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await unlockAuth(pin);
      onUnlock(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Incorrect PIN.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReset(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result = await resetPinWithEnv({
        reset_pin: resetPinInput,
        new_pin: newPin,
      });
      onUnlock(result);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reset PIN.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-4">
      <div className="w-full max-w-md bg-white border border-slate-200 rounded-xl shadow-sm p-6 space-y-5">
        <div className="space-y-1">
          <h1 className="text-xl font-semibold text-slate-900">
            {resetMode ? "Reset your PIN" : "Enter your PIN"}
          </h1>
          <p className="text-sm text-slate-600">
            {resetMode
              ? "Enter the RESET_PIN from your .env file and choose a new PIN."
              : "Unlock Open English Teacher to continue your practice."}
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

        {resetPinConfigured && (
          <div className="rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-700">
            RESET_PIN is configured in .env. You can unlock with it or use Forgot PIN? below.
          </div>
        )}

        {!resetMode ? (
          <form onSubmit={handleUnlock} className="space-y-4">
            <div className="space-y-1">
              <label htmlFor="unlock-pin" className="block text-sm font-medium text-slate-700">
                PIN
              </label>
              <input
                id="unlock-pin"
                type="password"
                value={pin}
                onChange={(e) => setPin(e.target.value)}
                placeholder="Enter your PIN"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? "Unlocking..." : "Unlock"}
            </button>

            <div className="text-center">
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setResetMode(true);
                }}
                className="text-sm text-blue-600 hover:underline"
              >
                Forgot PIN?
              </button>
            </div>
          </form>
        ) : (
          <form onSubmit={handleReset} className="space-y-4">
            <div className="space-y-1">
              <label htmlFor="reset-env-pin" className="block text-sm font-medium text-slate-700">
                RESET_PIN from .env
              </label>
              <input
                id="reset-env-pin"
                type="password"
                value={resetPinInput}
                onChange={(e) => setResetPinInput(e.target.value)}
                placeholder="Enter RESET_PIN"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div className="space-y-1">
              <label htmlFor="reset-new-pin" className="block text-sm font-medium text-slate-700">
                New PIN
              </label>
              <input
                id="reset-new-pin"
                type="password"
                value={newPin}
                onChange={(e) => setNewPin(e.target.value)}
                placeholder="4 to 64 characters"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="w-full rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {submitting ? "Resetting..." : "Reset PIN & Unlock"}
            </button>

            <div className="text-center">
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setResetMode(false);
                }}
                className="text-sm text-slate-600 hover:underline"
              >
                Back to PIN unlock
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
