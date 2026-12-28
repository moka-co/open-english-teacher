import type { RefObject } from "react";

import {
  DEFAULT_B2_THEMES,
  DIFFICULTY_OPTIONS,
  type Difficulty,
  formatThemeLabel,
} from "../api/practice";
import { VoiceRecordButton } from "./VoiceRecordButton";

interface ChatComposerProps {
  value: string;
  isLoading: boolean;
  isRecording: boolean;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onToggleRecording: () => void;
  onCancelRecording?: () => void;
  getLevel?: () => number;
  /** Set while a sentence is waiting to be read: returns to the practice card. */
  onBackToSentence?: () => void;
  messageBoxRef?: RefObject<HTMLTextAreaElement | null>;
  themes?: readonly string[];
  topic?: string;
  difficulty?: Difficulty | "";
  onTopicChange?: (topic: string) => void;
  onDifficultyChange?: (difficulty: Difficulty | "") => void;
}

const noop = () => {};

export function ChatComposer({
  value,
  isLoading,
  isRecording,
  onChange,
  onSubmit,
  onToggleRecording,
  onCancelRecording,
  getLevel,
  onBackToSentence,
  messageBoxRef,
  themes = DEFAULT_B2_THEMES,
  topic = "",
  difficulty = "",
  onTopicChange = noop,
  onDifficultyChange = noop,
}: ChatComposerProps) {
  return (
    <div className="shrink-0 border-t border-slate-200 bg-white px-4 py-4 md:px-8">
      <div className="mx-auto mb-2.5 flex max-w-3xl flex-wrap items-center gap-3">
        <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
          <span>Topic</span>
          <select
            aria-label="Topic"
            value={topic}
            disabled={isLoading}
            onChange={(event) => onTopicChange(event.target.value)}
            className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="">Automatic (from plan)</option>
            {themes.map((item) => (
              <option key={item} value={item}>
                {formatThemeLabel(item)}
              </option>
            ))}
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
          <span>Difficulty</span>
          <select
            aria-label="Difficulty"
            value={difficulty}
            disabled={isLoading}
            onChange={(event) =>
              onDifficultyChange(event.target.value as Difficulty | "")
            }
            className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="">Automatic (from plan)</option>
            {DIFFICULTY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
        {onBackToSentence && (
          <button
            type="button"
            onClick={onBackToSentence}
            disabled={isRecording}
            className="ml-auto rounded px-2 py-1 text-xs font-medium text-blue-700 hover:bg-blue-50 disabled:opacity-50"
          >
            Back to the sentence
          </button>
        )}
      </div>
      <form
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
        className="mx-auto flex max-w-3xl flex-wrap items-end justify-end gap-3"
      >
        <textarea
          ref={messageBoxRef}
          aria-label="Message"
          rows={2}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              onSubmit();
            }
          }}
          placeholder="Message your English tutor..."
          className="min-w-40 flex-1 resize-none rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
        <VoiceRecordButton
          isRecording={isRecording}
          disabled={isLoading}
          onToggle={onToggleRecording}
          onCancel={onCancelRecording}
          getLevel={getLevel}
        />
        <button
          type="submit"
          disabled={isLoading || !value.trim()}
          className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
        >
          Send
        </button>
      </form>
    </div>
  );
}
