import { useEffect, useState } from "react";

import { StrokeIcon } from "./icons";

interface VoiceRecordButtonProps {
  isRecording: boolean;
  disabled?: boolean;
  /** Show a wide, labelled button, for screens where speaking is the main action. */
  prominent?: boolean;
  onToggle: () => void;
  onCancel?: () => void;
  /** Current loudness of the microphone, from 0 to 1. */
  getLevel?: () => number;
}

const UPDATE_MS = 100;
// Normal speech has an RMS of about 0.05 to 0.2, so scale it up to fill the bar.
const LEVEL_SCALE = 600;

function RecordingStatus({ getLevel }: { getLevel?: () => number }) {
  const [startedAt] = useState(() => Date.now());
  const [status, setStatus] = useState({ seconds: 0, level: 0 });

  useEffect(() => {
    const timer = setInterval(() => {
      setStatus({
        seconds: Math.floor((Date.now() - startedAt) / 1000),
        level: Math.min(100, Math.round((getLevel?.() ?? 0) * LEVEL_SCALE)),
      });
    }, UPDATE_MS);
    return () => clearInterval(timer);
  }, [getLevel, startedAt]);

  const { seconds, level } = status;
  return (
    <span className="inline-flex items-center gap-2 text-xs text-slate-600">
      <span className="tabular-nums">
        {Math.floor(seconds / 60)}:{String(seconds % 60).padStart(2, "0")}
      </span>
      <span
        aria-hidden="true"
        title="Microphone level"
        className="h-1.5 w-16 overflow-hidden rounded-full bg-slate-200"
      >
        <span
          data-testid="recording-level"
          className="block h-full rounded-full bg-blue-600 transition-[width] duration-100"
          style={{ width: `${level}%` }}
        />
      </span>
    </span>
  );
}

export function VoiceRecordButton({
  isRecording,
  disabled,
  prominent = false,
  onToggle,
  onCancel,
  getLevel,
}: VoiceRecordButtonProps) {
  const idleStyle = prominent
    ? "border-blue-600 bg-blue-600 text-white hover:bg-blue-700"
    : "border-slate-300 bg-white text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700";

  return (
    <div className="inline-flex flex-wrap items-center gap-3">
      <button
        type="button"
        onClick={onToggle}
        disabled={disabled}
        aria-label={isRecording ? "Stop recording" : "Record audio"}
        aria-pressed={isRecording}
        aria-keyshortcuts="Alt+R"
        title={isRecording ? "Stop and send (Alt+R)" : "Record audio (Alt+R)"}
        className={`inline-flex items-center gap-2 rounded-xl border text-sm font-medium transition disabled:cursor-not-allowed disabled:border-slate-200 disabled:bg-slate-100 disabled:text-slate-400 ${
          prominent ? "px-5 py-3" : "px-3.5 py-2.5"
        } ${isRecording ? "border-red-300 bg-red-50 text-red-700 hover:bg-red-100" : idleStyle}`}
      >
        {isRecording ? (
          <>
            <svg aria-hidden="true" viewBox="0 0 16 16" className="h-4 w-4 fill-current">
              <rect x="3" y="3" width="10" height="10" rx="2" />
            </svg>
            <span>{prominent ? "Stop and send" : "Recording..."}</span>
          </>
        ) : (
          <>
            <StrokeIcon className={prominent ? "h-5 w-5" : "h-4 w-4"}>
              <path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" />
              <path d="M19 10v2a7 7 0 0 1-14 0v-2" />
              <line x1="12" x2="12" y1="19" y2="22" />
            </StrokeIcon>
            {prominent && <span>Read it aloud</span>}
          </>
        )}
      </button>
      {isRecording && <RecordingStatus getLevel={getLevel} />}
      {isRecording && onCancel && (
        <button
          type="button"
          onClick={onCancel}
          aria-label="Cancel recording"
          title="Discard this recording (Esc)"
          className="rounded-lg px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
        >
          Cancel
        </button>
      )}
    </div>
  );
}
