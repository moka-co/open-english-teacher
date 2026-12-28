import { type CurrentSentence, formatThemeLabel } from "../api/practice";
import { PronunciationExamples } from "./PronunciationExamples";
import { VoiceRecordButton } from "./VoiceRecordButton";

interface PracticeCardProps {
  sentence: CurrentSentence;
  sessionId: number | null;
  isRecording: boolean;
  disabled: boolean;
  onToggleRecording: () => void;
  onCancelRecording: () => void;
  getLevel: () => number;
  onHide: () => void;
}

/** Keeps the sentence to read aloud in view while the chat scrolls above it. */
export function PracticeCard({
  sentence,
  sessionId,
  isRecording,
  disabled,
  onToggleRecording,
  onCancelRecording,
  getLevel,
  onHide,
}: PracticeCardProps) {
  return (
    <section
      aria-label="Practice sentence"
      className="shrink-0 border-t border-blue-100 bg-blue-50/60 px-4 py-4 md:px-8"
    >
      <div className="mx-auto max-w-3xl">
        <div className="flex items-center gap-3 text-xs text-slate-600">
          <span className="font-semibold text-blue-700">
            {sentence.is_review ? "Review" : formatThemeLabel(sentence.topic)}
          </span>
          <span>
            Try {sentence.attempt} of {sentence.max_attempts}
          </span>
          <button
            type="button"
            onClick={onHide}
            disabled={isRecording}
            className="ml-auto rounded px-2 py-0.5 font-medium hover:bg-blue-100 hover:text-blue-700 disabled:opacity-50"
          >
            Hide
          </button>
        </div>
        <PronunciationExamples examples={[sentence.text]} sessionId={sessionId} large />
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <VoiceRecordButton
            prominent
            isRecording={isRecording}
            disabled={disabled}
            onToggle={onToggleRecording}
            onCancel={onCancelRecording}
            getLevel={getLevel}
          />
          {!isRecording && (
            <span className="text-xs text-slate-500">
              Press again to send. It also stops after 30 seconds of silence.
            </span>
          )}
        </div>
      </div>
    </section>
  );
}
