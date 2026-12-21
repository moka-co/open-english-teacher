import { useEffect, useRef, useState } from "react";

import {
  clearPlaybackCoordinator,
  startExclusivePlayback,
} from "../audio/playbackCoordinator";

interface PronunciationExamplesProps {
  examples: string[];
  sessionId?: number | null;
}

interface ParsedToken {
  leading: string;
  core: string;
  trailing: string;
  playable: boolean;
}

const TOKEN_PUNCTUATION_RE =
  /^([.,!?;:"“”‘’()[\]—–-]*)(.+?)([.,!?;:"“”‘’()[\]—–-]*)$/;

function splitPhraseTokens(phrase: string): ParsedToken[] {
  return phrase
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((raw) => {
      const match = TOKEN_PUNCTUATION_RE.exec(raw);
      if (!match) {
        return { leading: "", core: raw, trailing: "", playable: false };
      }
      const [, leading, core, trailing] = match;
      const playable = /[a-zA-Z\u00C0-\u024F]/.test(core);
      return { leading, core, trailing, playable };
    });
}

function buildPronounceUrl(text: string, sessionId?: number | null): string {
  const base = `/api/voice/pronounce?text=${encodeURIComponent(text)}`;
  return typeof sessionId === "number"
    ? `${base}&session_id=${sessionId}`
    : base;
}

function PlayIcon({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <polygon points="6 4 20 12 6 20 6 4" />
    </svg>
  );
}

function StopIcon({ className = "h-3.5 w-3.5" }: { className?: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      <rect x="6" y="6" width="12" height="12" rx="2" />
    </svg>
  );
}

export function PronunciationExamples({
  examples,
  sessionId,
}: PronunciationExamplesProps) {
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);
  const player = useRef<HTMLAudioElement | null>(null);
  const stopRef = useRef<() => void>(() => {});

  function stop() {
    player.current?.pause();
    player.current = null;
    setActiveKey(null);
    clearPlaybackCoordinator(stopRef.current);
  }
  stopRef.current = stop;

  useEffect(() => () => stopRef.current(), []);

  if (!examples || examples.length === 0) {
    return null;
  }

  function playText(text: string, key: string) {
    startExclusivePlayback(stopRef.current);
    const audio = new Audio(buildPronounceUrl(text, sessionId));
    const fail = () => {
      if (player.current === audio) {
        player.current = null;
        setActiveKey(null);
        setFailed(true);
        clearPlaybackCoordinator(stopRef.current);
      }
    };
    audio.onended = () => {
      if (player.current === audio) {
        player.current = null;
        setActiveKey(null);
        clearPlaybackCoordinator(stopRef.current);
      }
    };
    audio.onerror = fail;
    player.current = audio;
    setFailed(false);
    setActiveKey(key);
    void audio.play().catch(fail);
  }

  return (
    <div
      className="mt-2 flex max-w-xl flex-wrap items-center gap-2"
      aria-label="Pronunciation examples"
    >
      {examples.map((item, itemIdx) => {
        const words = item.trim().split(/\s+/).filter(Boolean);
        const itemKey = `item-${itemIdx}`;

        if (words.length <= 1) {
          const isPlaying = activeKey === itemKey;
          return (
            <button
              key={itemKey}
              type="button"
              onClick={() => (isPlaying ? stop() : playText(item, itemKey))}
              aria-label={
                isPlaying
                  ? `Stop pronunciation of ${item}`
                  : `Pronounce ${item}`
              }
              aria-pressed={isPlaying}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                isPlaying
                  ? "border-blue-400 bg-blue-50 text-blue-700"
                  : "border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
              }`}
            >
              {isPlaying ? <StopIcon /> : <PlayIcon />}
              <span>{item}</span>
            </button>
          );
        }

        const isPhrasePlaying = activeKey === itemKey;
        const tokens = splitPhraseTokens(item);

        return (
          <div
            key={itemKey}
            className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs shadow-xs"
          >
            <button
              type="button"
              onClick={() =>
                isPhrasePlaying ? stop() : playText(item, itemKey)
              }
              aria-label={
                isPhrasePlaying
                  ? "Stop pronunciation"
                  : `Pronounce phrase: ${item}`
              }
              aria-pressed={isPhrasePlaying}
              title={
                isPhrasePlaying
                  ? "Stop pronunciation"
                  : `Pronounce phrase: ${item}`
              }
              className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                isPhrasePlaying
                  ? "bg-blue-100 text-blue-700"
                  : "bg-slate-100 text-slate-600 hover:bg-blue-50 hover:text-blue-700"
              }`}
            >
              {isPhrasePlaying ? <StopIcon /> : <PlayIcon />}
            </button>
            <div className="flex flex-wrap items-baseline gap-x-1 gap-y-0.5 leading-relaxed">
              {tokens.map((token, tokenIdx) => {
                const wordKey = `${itemKey}-w-${tokenIdx}`;
                const isWordPlaying = activeKey === wordKey;
                return (
                  <span key={wordKey} className="inline-flex items-baseline">
                    {token.leading && (
                      <span className="text-slate-500">{token.leading}</span>
                    )}
                    {token.playable ? (
                      <button
                        type="button"
                        onClick={() =>
                          isWordPlaying
                            ? stop()
                            : playText(token.core, wordKey)
                        }
                        aria-label={`Pronounce word: ${token.core}`}
                        aria-pressed={isWordPlaying}
                        className={`rounded px-0.5 font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                          isWordPlaying
                            ? "bg-blue-100 text-blue-700"
                            : "text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                        }`}
                      >
                        {token.core}
                      </button>
                    ) : (
                      <span className="text-slate-600">{token.core}</span>
                    )}
                    {token.trailing && (
                      <span className="text-slate-500">{token.trailing}</span>
                    )}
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
