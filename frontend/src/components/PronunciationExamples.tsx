import { useExclusivePlayer } from "../audio/playbackCoordinator";
import { PlayIcon, SpinnerIcon, StopIcon } from "./icons";

interface PronunciationExamplesProps {
  examples: string[];
  sessionId?: number | null;
}

// Matches any non-empty token: a lone punctuation mark ends up in the core group.
const TOKEN_PUNCTUATION_RE =
  /^([.,!?;:"“”‘’()[\]—–-]*)(.+?)([.,!?;:"“”‘’()[\]—–-]*)$/;

export function PronunciationExamples({
  examples,
  sessionId,
}: PronunciationExamplesProps) {
  const { activeKey, loadingKey, failed, toggle } = useExclusivePlayer();
  const sessionParam =
    typeof sessionId === "number" ? `&session_id=${sessionId}` : "";

  function playButtonProps(text: string, key: string) {
    const url = `/api/voice/pronounce?text=${encodeURIComponent(text)}${sessionParam}`;
    return {
      type: "button" as const,
      onClick: () => toggle(url, key),
      "aria-pressed": activeKey === key,
    };
  }

  return (
    <div
      className="mt-2 flex max-w-xl flex-wrap items-center gap-2"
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

        if (words.length === 1) {
          return (
            <button
              key={itemKey}
              {...playButtonProps(item, itemKey)}
              aria-label={`${isPlaying ? "Stop pronunciation of" : "Pronounce"} ${item}`}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                isPlaying
                  ? "border-blue-400 bg-blue-50 text-blue-700"
                  : "border-slate-200 bg-white text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
              }`}
            >
              {icon}
              <span>{item}</span>
            </button>
          );
        }

        const label = isPlaying ? "Stop pronunciation" : `Pronounce phrase: ${item}`;
        return (
          <div
            key={itemKey}
            className="flex flex-wrap items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs shadow-xs"
          >
            <button
              {...playButtonProps(item, itemKey)}
              aria-label={label}
              title={label}
              className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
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
                return (
                  <span key={wordKey} className="inline-flex items-baseline">
                    {leading && <span className="text-slate-500">{leading}</span>}
                    {/[a-zA-Z\u00C0-\u024F]/.test(core) ? (
                      <button
                        {...playButtonProps(core, wordKey)}
                        aria-label={`Pronounce word: ${core}`}
                        className={`inline-flex items-center rounded px-0.5 font-medium transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-200 ${
                          activeKey === wordKey
                            ? "bg-blue-100 text-blue-700"
                            : "text-slate-700 hover:bg-blue-50 hover:text-blue-700"
                        }`}
                      >
                        {loadingKey === wordKey && (
                          <SpinnerIcon className="mr-1 h-3 w-3 shrink-0" />
                        )}
                        {core}
                      </button>
                    ) : (
                      <span className="text-slate-600">{core}</span>
                    )}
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
