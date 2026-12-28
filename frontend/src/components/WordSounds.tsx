import type { WordScore } from "../api/chat";
import { PronunciationExamples } from "./PronunciationExamples";
import { ReplayButton } from "./ReplayButton";

interface WordSoundsProps {
  word: WordScore;
  audioPath?: string;
  audioUrl?: string;
  sessionId?: number | null;
}

/** The British sounds of a word, played on opening, next to the sounds that were heard. */
export function WordSounds({ word, audioPath, audioUrl, sessionId }: WordSoundsProps) {
  return (
    <div
      role="group"
      aria-label={`Sounds in ${word.word}`}
      className="mt-3 grid grid-cols-[auto_1fr_auto] items-center gap-x-3 gap-y-1 border-t border-slate-200 pt-3 text-xs"
    >
      <span className="font-medium text-slate-500">British</span>
      <span className="text-slate-800">{word.expected && `/${word.expected}/`}</span>
      <PronunciationExamples examples={[word.example ?? word.word]} sessionId={sessionId} autoPlay />
      <span className="font-medium text-slate-500">You said</span>
      <span className="text-slate-800">{word.heard && `/${word.heard}/`}</span>
      {audioPath || audioUrl ? (
        <ReplayButton audioPath={audioPath} audioUrl={audioUrl} />
      ) : (
        <span />
      )}
    </div>
  );
}
