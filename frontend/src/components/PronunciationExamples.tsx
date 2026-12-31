import { useEffect, useRef } from "react";

import { useExclusivePlayer } from "../audio/playbackCoordinator";
import { splitCompound } from "../pronunciation/reading";
import { PlayIcon, SpinnerIcon, StopIcon } from "./icons";

interface PronunciationExamplesProps {
  examples: string[];
  sessionId?: number | null;
  /** Message the examples belong to: a sentence already written there is not repeated. */
  messageText?: string;
  /** Bigger text, for the sentence the student is about to read. */
  large?: boolean;
  /** Play the first example as soon as it appears. */
  autoPlay?: boolean;
  /** Words to improve, placed by `locateWrongWords`. Clicking one calls `onMarkClick`. */
  markedWords?: Map<string, number>;
  openMark?: number | null;
  onMarkClick?: (mark: number) => void;
  /** Lowercased words to highlight in soft red while keeping click-to-pronounce. */
  highlightedWords?: ReadonlySet<string>;
}

/** Compare text without Markdown marks or spacing differences. */
export function plainText(text: string): string {
  return text.replace(/[*_`]/g, "").replace(/\s+/g, " ").trim().toLowerCase();
}

// Matches any non-empty token: a lone punctuation mark ends up in the core group.
const TOKEN_PUNCTUATION_RE =
  /^([.,!?;:"“”‘’()[\]—–-]*)(.+?)([.,!?;:"“”‘’()[\]—–-]*)$/;

export function PronunciationExamples({
  examples,
  sessionId,
  messageText,
  large = false,
  autoPlay = false,
  markedWords,
  openMark,
  onMarkClick,
  highlightedWords,
}: PronunciationExamplesProps) {
  const { activeKey, loadingKey, failed, toggle } = useExclusivePlayer();
  const sessionParam =
    typeof sessionId === "number" ? `&session_id=${sessionId}` : "";

  const container = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (autoPlay) {
      // Delayed so that React's double mount in development asks for the audio once.
      const timer = setTimeout(() => container.current?.querySelector("button")?.click());
      return () => clearTimeout(timer);
    }
  }, [autoPlay]);

  function playButtonProps(text: string, key: string) {
    const url = `/api/voice/pronounce?text=${encodeURIComponent(text)}${sessionParam}`;
    return {
      type: "button" as const,
      onClick: () => toggle(url, key),
      "aria-pressed": activeKey === key,
    };
  }

  function renderWord(text: string, key: string, mark?: number, highlighted = false) {
    if (mark !== undefined) {
      return (
        <button
          key={key}
          type="button"
          data-word-wrong="true"
          aria-label={`Compare the sounds of ${text}`}
          aria-expanded={openMark === mark}
          onClick={() => onMarkClick?.(mark)}
          className="rounded bg-red-100 px-1 font-medium text-red-700 underline decoration-dotted underline-offset-4 transition hover:bg-red-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-300"
        >
          {text}
        </button>
      );
    }
    if (!/[a-zA-Z\u00C0-\u024F]/.test(text)) {
      return (
        <span key={key} className="text-slate-600">
          {text}
        </span>
      );
    }
    return (
      <button
        key={key}
        {...playButtonProps(text, key)}
        data-review-wrong={highlighted ? "true" : undefined}
        aria-label={`Pronounce word: ${text}`}
        className={
          highlighted
            ? `inline-flex items-center rounded px-1 py-0.5 font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-300 ${
                activeKey === key
                  ? "bg-red-200 text-red-800"
                  : "bg-red-100 text-red-700 hover:bg-red-200"
              }`
            : `inline-flex items-center rounded px-0.5 font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                activeKey === key
                  ? "bg-blue-100 text-blue-700"
                  : "text-slate-700 hover:bg-blue-50 hover:text-blue-700"
              }`
        }
      >
        {loadingKey === key && <SpinnerIcon className="mr-1 h-3 w-3 shrink-0" />}
        {text}
      </button>
    );
  }

  return (
    <div
      ref={container}
      className={`${large ? "mt-1.5" : "mt-2 max-w-xl"} flex flex-wrap items-center gap-2`}
      aria-label="Pronunciation examples"
    >
      {examples.map((item, itemIdx) => {
        const words = item.trim().split(/\s+/);
        const itemKey = `item-${itemIdx}`;
        const isPlaying = activeKey === itemKey;
        const icon = isPlaying ? (
          loadingKey === itemKey ? (
            <SpinnerIcon />
          ) : (
            <StopIcon />
          )
        ) : (
          <PlayIcon />
        );

        const isRepeated =
          words.length > 1 && !!messageText && plainText(messageText).includes(plainText(item));

        if (words.length === 1 || isRepeated) {
          const label = isRepeated ? "phrase: " : "";
          return (
            <button
              key={itemKey}
              {...playButtonProps(item, itemKey)}
              aria-label={`${isPlaying ? "Stop pronunciation of" : "Pronounce"} ${label}${item}`}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                isPlaying
                  ? "border-blue-400 bg-blue-50 text-blue-700"
                  : "border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
              }`}
            >
              {icon}
              <span>{isRepeated ? "Listen to the sentence" : item}</span>
            </button>
          );
        }

        const label = isPlaying ? "Stop pronunciation" : `Pronounce phrase: ${item}`;
        return (
          <div
            key={itemKey}
            className={
              large
                ? "flex items-start gap-3 text-lg text-slate-900 md:text-xl"
                : "flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs shadow-xs"
            }
          >
            <button
              {...playButtonProps(item, itemKey)}
              aria-label={label}
              title={label}
              className={`inline-flex ${large ? "h-8 w-8" : "h-6 w-6"} shrink-0 items-center justify-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                isPlaying
                  ? "bg-blue-100 text-blue-700"
                  : "bg-slate-100 text-slate-600 hover:bg-blue-50 hover:text-blue-700"
              }`}
            >
              {icon}
            </button>
            <div className="flex flex-wrap items-baseline gap-x-1 gap-y-0.5 leading-relaxed">
              {words.map((word, wordIdx) => {
                const [, leading, core, trailing] = TOKEN_PUNCTUATION_RE.exec(word)!;
                const wordKey = `${itemKey}-w-${wordIdx}`;
                const coreIsHighlighted = highlightedWords?.has(core.toLowerCase()) ?? false;
                const parts = splitCompound(core);
                const hasMark = parts.some((part) => markedWords?.has(`${wordIdx}-${part.partIndex}`));
                const hasPartHighlight =
                  !coreIsHighlighted &&
                  parts.length > 1 &&
                  parts.some(
                    (part) =>
                      part.partIndex !== null && highlightedWords?.has(part.text.toLowerCase()),
                  );
                return (
                  <span key={wordKey} className="inline-flex items-baseline">
                    {leading && <span className="text-slate-500">{leading}</span>}
                    {hasMark || hasPartHighlight
                      ? parts.map(({ text, partIndex }, index) =>
                          renderWord(
                            text,
                            `${wordKey}-${index}`,
                            markedWords?.get(`${wordIdx}-${partIndex}`),
                            partIndex !== null &&
                              (highlightedWords?.has(text.toLowerCase()) ?? false),
                          ),
                        )
                      : renderWord(core, wordKey, undefined, coreIsHighlighted)}
                    {trailing && <span className="text-slate-500">{trailing}</span>}
                  </span>
                );
              })}
            </div>
          </div>
        );
      })}
      {failed && (
        <span role="status" className="text-xs text-red-600">
          Pronunciation unavailable
        </span>
      )}
    </div>
  );
}
