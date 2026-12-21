interface VoiceRecordButtonProps {
  isRecording: boolean;
  disabled?: boolean;
  onToggle: () => void;
}

export function VoiceRecordButton({
  isRecording,
  disabled = false,
  onToggle,
}: VoiceRecordButtonProps) {
  return (
    <button
      type="button"
      onClick={onToggle}
      disabled={disabled}
      aria-label={isRecording ? "Stop recording" : "Record audio"}
      aria-pressed={isRecording}
      className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-100 disabled:text-slate-400 ${
        isRecording
          ? "border-red-300 bg-red-50 text-red-700 hover:bg-red-100"
          : "border-slate-300 bg-white text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
      }`}
    >
      {isRecording ? (
        <>
          <svg
            aria-hidden="true"
            viewBox="0 0 16 16"
            className="h-4 w-4 fill-current"
          >
            <rect x="3" y="3" width="10" height="10" rx="2" />
          </svg>
          <span>Recording...</span>
        </>
      ) : (
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="h-4 w-4"
        >
          <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
          <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
          <line x1="12" x2="12" y1="19" y2="22" />
        </svg>
      )}
    </button>
  );
}
