import { formatActiveMinutes, type SessionStatsSummary } from "../api/statistics";

interface LastSessionBannerProps {
  summary: SessionStatsSummary;
  label?: string;
}

export function LastSessionBanner({
  summary,
  label = "Last session",
}: LastSessionBannerProps) {
  return (
    <section
      aria-label="Last session summary"
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900">{label}</h3>
        <span className="text-xs text-slate-500">{summary.title}</span>
      </div>

      <div className="grid grid-cols-3 gap-3">
        <div className="rounded-xl bg-slate-50 px-3 py-2.5">
          <p className="text-xs font-medium text-slate-500">New words learned</p>
          <p className="mt-1 text-lg font-semibold text-blue-700">
            {summary.new_words_learned}
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 px-3 py-2.5">
          <p className="text-xs font-medium text-slate-500">Words corrected</p>
          <p className="mt-1 text-lg font-semibold text-slate-900">
            {summary.words_corrected}
          </p>
        </div>

        <div className="rounded-xl bg-slate-50 px-3 py-2.5">
          <p className="text-xs font-medium text-slate-500">Active minutes</p>
          <p className="mt-1 text-lg font-semibold text-slate-900">
            {formatActiveMinutes(summary.minutes_active)}
          </p>
        </div>
      </div>
    </section>
  );
}
