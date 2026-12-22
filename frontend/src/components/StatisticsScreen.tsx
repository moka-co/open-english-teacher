import { useEffect, useState } from "react";

import {
  deleteAllPersonalData,
  fetchUserSettings,
  updateUserSettings,
  type NativeLanguage,
  type UserSettings,
} from "../api/auth";
import type { ActiveSessionPayload } from "../api/sessions";
import { formatThemeLabel } from "../api/practice";
import {
  fetchStatistics,
  formatActiveMinutes,
  type StatisticsPayload,
} from "../api/statistics";
import { LastSessionBanner } from "./LastSessionBanner";

interface StatisticsScreenProps {
  onDataDeleted?: (payload: ActiveSessionPayload) => void;
}

export function StatisticsScreen({ onDataDeleted }: StatisticsScreenProps = {}) {
  const [stats, setStats] = useState<StatisticsPayload | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [userSettings, setUserSettings] = useState<UserSettings | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyMessage, setPrivacyMessage] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void fetchStatistics().then((payload) => {
      if (!active) {
        return;
      }
      setStats(payload);
      setIsLoading(false);
    });
    void fetchUserSettings().then((settings) => {
      if (!active || !settings) {
        return;
      }
      setUserSettings(settings);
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

  async function handleDeleteAllData() {
    setPrivacyBusy(true);
    setPrivacyMessage(null);
    try {
      const fresh = await deleteAllPersonalData();
      setConfirmDelete(false);
      onDataDeleted?.(fresh);
      const refreshedStats = await fetchStatistics();
      setStats(refreshedStats);
      setPrivacyMessage("All personal data deleted.");
    } catch (err) {
      setPrivacyMessage(err instanceof Error ? err.message : "Could not delete personal data.");
    } finally {
      setPrivacyBusy(false);
    }
  }

  const sessionToShow = stats?.last_session ?? stats?.current_session ?? null;
  const sessionLabel = stats?.last_session ? "Last session" : "Current session";

  return (
    <div className="flex-1 overflow-y-auto px-8 py-6">
      <div className="mx-auto flex max-w-4xl flex-col gap-6">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-lg font-semibold text-slate-900">Statistics</h2>
            <p className="mt-0.5 text-sm text-slate-500">
              Your pronunciation progress and B2 First study plan coverage.
            </p>
          </div>
        </div>

        {isLoading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500 shadow-sm">
            Loading statistics...
          </div>
        ) : !stats ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500 shadow-sm">
            Statistics are unavailable right now.
          </div>
        ) : (
          <>
            {sessionToShow ? (
              <LastSessionBanner summary={sessionToShow} label={sessionLabel} />
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-500 shadow-sm">
                No session activity recorded yet.
              </div>
            )}

            <section className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Total new words
                </p>
                <p className="mt-1 text-xl font-semibold text-blue-700">
                  {stats.totals.new_words_learned}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Total words corrected
                </p>
                <p className="mt-1 text-xl font-semibold text-slate-900">
                  {stats.totals.words_corrected}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Total active time
                </p>
                <p className="mt-1 text-xl font-semibold text-slate-900">
                  {formatActiveMinutes(stats.totals.minutes_active)}
                </p>
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                <p className="text-xs font-medium text-slate-500">
                  Topics completed
                </p>
                <p className="mt-1 text-xl font-semibold text-slate-900">
                  {stats.totals.completed_topics} / {stats.totals.total_topics}
                </p>
              </div>
            </section>

            {stats.difficult_words.length > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="text-sm font-semibold text-slate-900">
                  Most missed words
                </h3>
                <div className="mt-3 flex flex-wrap gap-2">
                  {stats.difficult_words.map((item) => (
                    <span
                      key={item.word}
                      className="inline-flex items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-medium text-red-700"
                    >
                      <span>{item.word}</span>
                      <span className="text-red-500">/ {item.phonemes} /</span>
                      <span className="font-semibold">×{item.times_wrong}</span>
                    </span>
                  ))}
                </div>
              </section>
            )}

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-slate-900">
                  B2 First study plan
                </h3>
                <span className="text-xs text-slate-500">
                  {stats.totals.total_learned_sentences} /{" "}
                  {stats.totals.total_target_sentences} sentences
                </span>
              </div>

              {stats.missing_topics.length > 0 ? (
                <div className="mt-3 rounded-xl bg-slate-50 p-3">
                  <p className="text-xs font-medium text-slate-600">
                    Topics still missing ({stats.missing_topics.length})
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {stats.missing_topics.map((topic) => (
                      <span
                        key={topic}
                        className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-xs text-slate-700"
                      >
                        {formatThemeLabel(topic)}
                      </span>
                    ))}
                  </div>
                </div>
              ) : (
                <div className="mt-3 rounded-xl bg-blue-50 px-3 py-2 text-xs font-medium text-blue-700">
                  All 14 B2 First topics completed
                </div>
              )}

              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
                {stats.topics.map((item) => {
                  const percent = Math.min(
                    100,
                    Math.round(
                      (item.learned_sentences /
                        Math.max(1, item.target_sentences)) *
                        100,
                    ),
                  );
                  return (
                    <div
                      key={item.topic}
                      className="rounded-xl border border-slate-200 bg-white p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <h4 className="text-sm font-semibold text-slate-900">
                          {formatThemeLabel(item.topic)}
                        </h4>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${
                            item.completed
                              ? "bg-blue-50 text-blue-700"
                              : "bg-slate-100 text-slate-600"
                          }`}
                        >
                          {item.completed
                            ? "Completed"
                            : `${item.remaining_sentences} left`}
                        </span>
                      </div>

                      <div className="mt-2 flex items-center justify-between text-xs text-slate-600">
                        <span>
                          {item.learned_sentences} / {item.target_sentences}
                        </span>
                        <span>{percent}%</span>
                      </div>

                      <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className="h-full rounded-full bg-blue-600"
                          style={{ width: `${percent}%` }}
                        />
                      </div>

                      <p className="mt-2 text-xs text-slate-500">
                        Easy {item.easy_learned}/{item.easy_target} · Medium{" "}
                        {item.medium_learned}/{item.medium_target} · Hard{" "}
                        {item.hard_learned}/{item.hard_target}
                      </p>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <div className="space-y-1">
                <h3 className="text-sm font-semibold text-slate-900">Data &amp; privacy</h3>
                <p className="text-xs text-slate-500">
                  Manage your native language focus, session retention, or delete all local practice data.
                </p>
              </div>

              {userSettings && (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1">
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

                  <div className="space-y-1">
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
                </div>
              )}

              {privacyMessage && (
                <p className="text-xs text-slate-600">{privacyMessage}</p>
              )}

              <div className="pt-2 border-t border-slate-100 flex flex-wrap items-center gap-3">
                {!confirmDelete ? (
                  <button
                    type="button"
                    disabled={privacyBusy}
                    onClick={() => setConfirmDelete(true)}
                    className="rounded-lg border border-red-300 bg-red-50 px-3 py-1.5 text-sm font-medium text-red-700 hover:bg-red-100 disabled:opacity-50"
                  >
                    Delete my data
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      disabled={privacyBusy}
                      onClick={() => void handleDeleteAllData()}
                      className="rounded-lg bg-red-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-700 disabled:opacity-50"
                    >
                      Confirm delete my data
                    </button>
                    <button
                      type="button"
                      disabled={privacyBusy}
                      onClick={() => setConfirmDelete(false)}
                      className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                    >
                      Cancel
                    </button>
                  </>
                )}
              </div>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
