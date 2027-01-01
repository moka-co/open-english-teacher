import { useState } from "react";

import type { WordScore } from "../api/chat";
import { getActiveCorrectionBlock } from "../pronunciation/activeBlock";
import { WordSounds } from "./WordSounds";

interface ScoredWordsStripProps {
  words: WordScore[];
  audioPath?: string;
  audioUrl?: string;
  sessionId?: number | null;
  passed?: boolean;
  keepPractising?: string[];
}

export function formatPassStatus(keepPractising?: string[]): string {
  const count = keepPractising?.length ?? 0;
  if (count === 0) {
    return "Passed";
  }
  return `Passed, ${count} ${count === 1 ? "word" : "words"} to keep practising`;
}

/** What the student said. Click a wrong word to compare its sounds. */
export function ScoredWordsStrip({
  words,
  audioPath,
  audioUrl,
  sessionId,
  passed = false,
  keepPractising,
}: ScoredWordsStripProps) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const keepSet = new Set((keepPractising ?? []).map((item) => item.toLowerCase()));
  const activeBlock = passed ? null : getActiveCorrectionBlock(words);
  const activeWrong = new Set(
    passed
      ? words
          .map((item, index) => (item.wrong && keepSet.has(item.word.toLowerCase()) ? index : -1))
          .filter((index) => index >= 0)
      : (activeBlock?.wrongIndices ?? []),
  );
  const laterCount = passed ? 0 : words.filter((item) => item.wrong).length - activeWrong.size;
  const openWord = openIndex !== null && activeWrong.has(openIndex) ? words[openIndex] : null;
  const highlightedWords = new Set(
    Array.from(activeWrong, (index) => words[index].word.toLowerCase()),
  );
  const earlierOnly = passed
    ? (keepPractising ?? []).filter((word) => !highlightedWords.has(word.toLowerCase()))
    : [];

  const renderWords = (from: number, to: number) =>
    words.slice(from, to).map((item, offset) => {
      const index = from + offset;
      return (
        <span key={`${index}-${item.word}`}>
          {offset > 0 ? " " : null}
          {activeWrong.has(index) ? (
            <button
              type="button"
              data-word-wrong="true"
              aria-expanded={openIndex === index}
              title="Compare the sounds"
              onClick={() => setOpenIndex(openIndex === index ? null : index)}
              className="cursor-pointer rounded bg-red-100 px-1 py-0.5 font-medium text-red-700 underline decoration-dotted underline-offset-2 hover:bg-red-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-300"
            >
              {item.word}
            </button>
          ) : (
            <span>{item.word}</span>
          )}
        </span>
      );
    });

  return (
    <div
      aria-label="Pronunciation word scores"
      className="max-w-xl rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm leading-relaxed text-slate-700 shadow-xs"
    >
      {passed && (
        <p className="mb-1.5 text-xs font-semibold text-blue-700">
          {formatPassStatus(keepPractising)}
          {earlierOnly.length > 0 ? ` (${earlierOnly.join(", ")})` : null}
        </p>
      )}
      {activeBlock ? (
        <>
          {renderWords(0, activeBlock.startIndex)}
          {activeBlock.startIndex > 0 ? " " : null}
          <span
            data-active-block="true"
            className="inline rounded-md bg-slate-100 px-1.5 py-0.5 text-slate-800"
          >
            {renderWords(activeBlock.startIndex, activeBlock.endIndex + 1)}
          </span>{" "}
          {renderWords(activeBlock.endIndex + 1, words.length)}
        </>
      ) : (
        renderWords(0, words.length)
      )}

      {laterCount > 0 && (
        <p className="mt-2 text-xs text-slate-500">
          {laterCount} more {laterCount === 1 ? "word" : "words"} to work on next
        </p>
      )}

      {openWord && (
        <WordSounds
          key={openIndex}
          word={openWord}
          audioPath={audioPath}
          audioUrl={audioUrl}
          sessionId={sessionId}
        />
      )}
    </div>
  );
}
