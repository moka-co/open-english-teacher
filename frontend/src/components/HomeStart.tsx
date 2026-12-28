interface HomeStartProps {
  dueCount: number;
  disabled: boolean;
  onStart: () => void;
  onReview: () => void;
  onChat: () => void;
}

const SECONDARY =
  "rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-medium text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700";

export function HomeStart({ dueCount, disabled, onStart, onReview, onChat }: HomeStartProps) {
  return (
    <div className="flex flex-wrap justify-center gap-3">
      <button
        type="button"
        onClick={onStart}
        disabled={disabled}
        className="rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:bg-slate-200 disabled:text-slate-500"
      >
        Start practising
      </button>
      {dueCount > 0 && (
        <button type="button" onClick={onReview} className={SECONDARY}>
          Review {dueCount} {dueCount === 1 ? "sentence" : "sentences"}
        </button>
      )}
      <button type="button" onClick={onChat} className={SECONDARY}>
        Just chat
      </button>
    </div>
  );
}
