import type { WordScore } from "../api/chat";
import { getActiveCorrectionBlock } from "../pronunciation/activeBlock";

interface ScoredWordsStripProps {
  words: WordScore[];
}

export function ScoredWordsStrip({ words }: ScoredWordsStripProps) {
  const activeBlock = getActiveCorrectionBlock(words);
  const activeWrong = new Set(activeBlock?.wrongIndices ?? []);

  const renderWord = (item: WordScore, index: number) => {
    const isWrong = activeWrong.has(index);
    return (
      <span key={`${index}-${item.word}`}>
        {index > 0 ? " " : null}
        {isWrong ? (
          <span
            data-word-wrong="true"
            title={item.expected ? `Expected /${item.expected}/` : undefined}
            className="rounded bg-red-100 px-1 py-0.5 font-medium text-red-700"
          >
            {item.word}
          </span>
        ) : (
          <span>{item.word}</span>
        )}
      </span>
    );
  };

  if (!activeBlock) {
    return (
      <div
        aria-label="Pronunciation word scores"
        className="mt-1.5 max-w-xl rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm leading-relaxed text-slate-700 shadow-xs"
      >
        {words.map((item, index) => renderWord(item, index))}
      </div>
    );
  }

  const before = words.slice(0, activeBlock.startIndex);
  const inside = words.slice(activeBlock.startIndex, activeBlock.endIndex + 1);
  const after = words.slice(activeBlock.endIndex + 1);

  return (
    <div
      aria-label="Pronunciation word scores"
      className="mt-1.5 max-w-xl rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm leading-relaxed text-slate-700 shadow-xs"
    >
      {before.map((item, idx) => renderWord(item, idx))}
      {before.length > 0 ? " " : null}
      <span
        data-active-block="true"
        className="inline rounded-md bg-slate-100 px-1.5 py-0.5 text-slate-800"
      >
        {inside.map((item, offset) => {
          const index = activeBlock.startIndex + offset;
          const isWrong = activeWrong.has(index);
          return (
            <span key={`${index}-${item.word}`}>
              {offset > 0 ? " " : null}
              {isWrong ? (
                <span
                  data-word-wrong="true"
                  title={item.expected ? `Expected /${item.expected}/` : undefined}
                  className="rounded bg-red-100 px-1 py-0.5 font-medium text-red-700"
                >
                  {item.word}
                </span>
              ) : (
                <span>{item.word}</span>
              )}
            </span>
          );
        })}
      </span>
      {after.length > 0 ? " " : null}
      {after.map((item, offset) => renderWord(item, activeBlock.endIndex + 1 + offset))}
    </div>
  );
}
