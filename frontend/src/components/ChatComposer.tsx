import { FormEvent, KeyboardEvent } from "react";

import { VoiceRecordButton } from "./VoiceRecordButton";

interface ChatComposerProps {
  value: string;
  canSend: boolean;
  isLoading: boolean;
  isRecording: boolean;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onToggleRecording: () => void;
}

export function ChatComposer({
  value,
  canSend,
  isLoading,
  isRecording,
  onChange,
  onSubmit,
  onToggleRecording,
}: ChatComposerProps) {
  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit();
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) {
        onSubmit();
      }
    }
  }

  return (
    <div className="shrink-0 border-t border-slate-200 bg-white px-8 py-4">
      <form
        onSubmit={handleFormSubmit}
        className="mx-auto flex max-w-3xl items-end gap-3"
      >
        <textarea
          aria-label="Message"
          rows={2}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Message your English tutor..."
          className="flex-1 resize-none rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
        />
        <VoiceRecordButton
          isRecording={isRecording}
          disabled={isLoading}
          onToggle={onToggleRecording}
        />
        <button
          type="submit"
          disabled={!canSend}
          className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
        >
          Send
        </button>
      </form>
    </div>
  );
}
