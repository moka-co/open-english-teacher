import { useEffect, useState } from "react";

import {
  deleteAllPersonalData,
  fetchUserSettings,
  updateUserSettings,
  type NativeLanguage,
  type UserSettings,
} from "../api/auth";
import { deleteAllSessions, type ActiveSessionPayload } from "../api/sessions";
import { DeleteConfirmation } from "./DeleteConfirmation";

interface SettingsScreenProps {
  onDataDeleted?: (payload: ActiveSessionPayload) => void;
}

export function SettingsScreen({ onDataDeleted }: SettingsScreenProps) {
  const [userSettings, setUserSettings] = useState<UserSettings | null>(null);
  const [confirming, setConfirming] = useState<"chats" | "data" | null>(null);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyMessage, setPrivacyMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchUserSettings().then((settings) => {
      if (active && settings) {
        setUserSettings(settings);
      }
    });
    return () => {
      active = false;
    };
  }, []);

  async function handleSettingsChange(patch: Partial<UserSettings>) {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      const updated = await updateUserSettings(patch);
      setUserSettings(updated);
      setPrivacyMessage("Preferences saved.");
    } catch (err) {
      setPrivacyMessage(err instanceof Error ? err.message : "Could not update preferences.");
    } finally {
      setPrivacyBusy(false);
    }
  }

  async function handleDelete(
    request: () => Promise<ActiveSessionPayload>,
    doneMessage: string,
  ) {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      const fresh = await request();
      setConfirming(null);
      onDataDeleted?.(fresh);
      setPrivacyMessage(doneMessage);
    } catch (err) {
      setPrivacyMessage(err instanceof Error ? err.message : "Could not delete the data.");
    } finally {
      setPrivacyBusy(false);
    }
  }

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 md:px-8">
      <div className="mx-auto max-w-2xl">
        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
          <div className="space-y-1">
            <h2 className="text-lg font-semibold text-slate-900">Settings</h2>
            <p className="text-sm text-slate-500">
              Your native language, and what the app keeps on this computer.
            </p>
          </div>

          {userSettings && (
            <div className="space-y-1 sm:max-w-xs">
                <label
                  htmlFor="settings-native-language"
                  className="block text-xs font-medium text-slate-700"
                >
                  Native language
                </label>
                <select
                  id="settings-native-language"
                  disabled={privacyBusy}
                  value={userSettings.native_language === "italian" ? "italian" : "generic"}
                  onChange={(e) =>
                    void handleSettingsChange({
                      native_language: e.target.value as NativeLanguage,
                    })
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                >
                  <option value="italian">Italian</option>
                  <option value="generic">Generic</option>
                </select>
            </div>
          )}

          <section aria-labelledby="my-data-heading" className="space-y-3 border-t border-slate-100 pt-4">
            <h3 id="my-data-heading" className="text-sm font-semibold text-slate-900">
              My Data
            </h3>

            {userSettings && (
              <div className="space-y-1 sm:max-w-xs">
                <label
                  htmlFor="settings-keep-data"
                  className="block text-xs font-medium text-slate-700"
                >
                  Keep my data
                </label>
                <select
                  id="settings-keep-data"
                  disabled={privacyBusy}
                  value={userSettings.keep_data ? "yes" : "no"}
                  onChange={(e) =>
                    void handleSettingsChange({ keep_data: e.target.value === "yes" })
                  }
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                >
                  <option value="yes">Yes</option>
                  <option value="no">No</option>
                </select>
              </div>
            )}

            {confirming === "chats" && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3">
                <DeleteConfirmation
                  question="Delete every chat?"
                  confirmLabel="Confirm delete all chats"
                  onConfirm={() => void handleDelete(deleteAllSessions, "All chats deleted.")}
                  onCancel={() => setConfirming(null)}
                />
              </div>
            )}
            {confirming === "data" && (
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={privacyBusy}
                  onClick={() => void handleDelete(deleteAllPersonalData, "All personal data deleted.")}
                  className="rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                >
                  Confirm delete my data
                </button>
                <button
                  type="button"
                  disabled={privacyBusy}
                  onClick={() => setConfirming(null)}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancel
                </button>
              </div>
            )}
            {confirming === null && (
              <div className="flex flex-wrap gap-3">
                <button
                  type="button"
                  disabled={privacyBusy}
                  onClick={() => setConfirming("chats")}
                  className="rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
                >
                  Delete all chats
                </button>
                <button
                  type="button"
                  disabled={privacyBusy}
                  onClick={() => setConfirming("data")}
                  className="rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
                >
                  Delete my data
                </button>
              </div>
            )}

            {privacyMessage && (
              <p role="status" className="text-xs text-slate-600">
                {privacyMessage}
              </p>
            )}
          </section>
        </section>
      </div>
    </div>
  );
}
