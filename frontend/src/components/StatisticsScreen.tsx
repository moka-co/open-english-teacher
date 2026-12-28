import { useEffect, useState } from "react";

import { formatThemeLabel } from "../api/practice";
import {
  fetchStatistics,
  formatActiveMinutes,
  type StatisticsPayload,
} from "../api/statistics";
import { LastSessionBanner } from "./LastSessionBanner";

interface StatisticsScreenProps {
  dueCount?: number;
  /** True while the tutor is busy, so a new exercise cannot start. */
  busy?: boolean;
  onReview?: () => void;
  onPractiseWords?: (words: string[]) => void;
}

const MAX_FOCUS_WORDS = 5;

export function StatisticsScreen({
  dueCount = 0,
  busy = false,
  onReview,
  onPractiseWords,
}: StatisticsScreenProps) {
  const [stats, setStats] = useState<StatisticsPayload | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let active = true;
    void fetchStatistics().then((payload) => {
      if (!active) {
        return;
      }
      setStats(payload);
      setIsLoading(false);
    });
    return () => {
      active = false;
    };
  }, []);

  const difficultWords = stats?.difficult_words ?? [];
  // Words already corrected come back in reviews, so practise the others first.
  const stillWrong = difficultWords.filter((item) => item.status === "wrong");
  const focusWords = (stillWrong.length > 0 ? stillWrong : difficultWords)
    .slice(0, MAX_FOCUS_WORDS)
    .map((item) => item.word);

  const sessionToShow = stats?.last_session ?? stats?.current_session ?? null;
  const sessionLabel = stats?.last_session ? "Last session" : "Current session";

  return (
    <div className="flex-1 overflow-y-auto px-4 py-6 md:px-8">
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
            {dueCount > 0 && (
              <section className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-blue-200 bg-blue-50 p-5">
                <p className="text-sm font-medium text-blue-900">
                  {dueCount === 1 ? "A sentence is" : "Some sentences are"} ready for review.
                </p>
                <button
                  type="button"
                  onClick={onReview}
                  className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
                >
                  Review {dueCount} {dueCount === 1 ? "sentence" : "sentences"}
                </button>
              </section>
            )}

            {stats.difficult_words.length > 0 && (
              <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Most missed words
                  </h3>
                  {onPractiseWords && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => onPractiseWords(focusWords)}
                      className="rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700 disabled:bg-slate-200 disabled:text-slate-500"
                    >
                      Practise these
                    </button>
                  )}
                </div>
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
                  New sentences this week
                </p>
                <p className="mt-1 text-xl font-semibold text-slate-900">
                  {stats.totals.new_sentences_this_week ?? 0}
                </p>
              </div>
            </section>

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

              {stats.missing_topics.length === 0 && (
                <div className="mt-3 rounded-xl bg-blue-50 px-3 py-2 text-xs font-medium text-blue-700">
                  All B2 First topics completed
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
          </>
        )}
      </div>
    </div>
  );
}
