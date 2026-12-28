import { useState } from "react";

import type { ChatMessage } from "../api/chat";
import { type CurrentSentence, formatThemeLabel } from "../api/practice";
import { getActiveCorrectionBlock } from "../pronunciation/activeBlock";
import { locateWrongWords } from "../pronunciation/reading";
import { PronunciationExamples } from "./PronunciationExamples";
import { VoiceRecordButton } from "./VoiceRecordButton";
import { WordSounds } from "./WordSounds";

interface PracticeCardProps {
  sentence: CurrentSentence;
  /** The last recording of this sentence, once it has been scored. */
  attempt?: ChatMessage;
  sessionId: number | null;
  isRecording: boolean;
  disabled: boolean;
  onToggleRecording: () => void;
  onCancelRecording: () => void;
  getLevel: () => number;
  onType: () => void;
}

/** The sentence to read aloud, with the words to improve marked on it. */
export function PracticeCard({
  sentence,
  attempt,
  sessionId,
  isRecording,
  disabled,
  onToggleRecording,
  onCancelRecording,
  getLevel,
  onType,
}: PracticeCardProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const words = attempt?.words ?? [];
  const wrongIndices = getActiveCorrectionBlock(words)?.wrongIndices ?? [];
  const wrongWords = locateWrongWords(sentence.text, words, wrongIndices);
  const openWord = openIndex !== null && wrongIndices.includes(openIndex) ? words[openIndex] : null;
  const laterCount = words.filter((item) => item.wrong).length - wrongIndices.length;

  return (
    <section
      aria-label="Practice sentence"
      className="shrink-0 border-t border-slate-200 bg-white px-4 py-5 md:px-8"
    >
      <div className="mx-auto max-w-3xl">
        <p className="flex items-center gap-3 text-xs text-slate-500">
          <span>{sentence.is_review ? "Review" : formatThemeLabel(sentence.topic)}</span>
          <span>
            Try {sentence.attempt} of {sentence.max_attempts}
          </span>
        </p>
        <PronunciationExamples
          examples={[sentence.text]}
          sessionId={sessionId}
          large
          markedWords={wrongWords}
          openMark={openWord ? openIndex : null}
          onMarkClick={(index) => setOpenIndex(openIndex === index ? null : index)}
        />
        {laterCount > 0 && (
          <p className="mt-1 text-xs text-slate-500">
            {laterCount} more {laterCount === 1 ? "word" : "words"} to work on next
          </p>
        )}
        {openWord && (
          <div className="max-w-md">
            <WordSounds
              key={openIndex}
              word={openWord}
              audioPath={attempt?.audio_path}
              audioUrl={attempt?.audio_url}
              sessionId={sessionId}
            />
          </div>
        )}
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <VoiceRecordButton
            prominent
            isRecording={isRecording}
            disabled={disabled}
            onToggle={onToggleRecording}
            onCancel={onCancelRecording}
            getLevel={getLevel}
          />
          {!isRecording && (
            <button
              type="button"
              onClick={onType}
              className="rounded px-2 py-1 text-xs font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            >
              Type instead
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
