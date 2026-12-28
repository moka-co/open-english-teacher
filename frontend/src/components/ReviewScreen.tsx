import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchDueReviews,
  submitReviewAttempt,
  type ReviewAttemptResult,
  type ReviewCard,
} from "../api/review";
import { formatWhen } from "../api/dates";
import { useRecordingShortcut } from "../audio/useRecordingShortcut";
import { useVoiceRecorder } from "../audio/useVoiceRecorder";
import { PronunciationExamples } from "./PronunciationExamples";
import { ReplayButton } from "./ReplayButton";
import { ScoredWordsStrip } from "./ScoredWordsStrip";
import { VoiceRecordButton } from "./VoiceRecordButton";

interface ReviewScreenProps {
  sessionId: number | null;
  onReviewed?: () => void;
}

const TOKEN_PUNCTUATION_RE = /^([.,!?;:"“”‘’()[\]—–-]*)(.+?)([.,!?;:"“”‘’()[\]—–-]*)$/;

function renderHighlightedSentence(text: string, wrongWords: string[]) {
  const wrongSet = new Set(wrongWords.map((w) => w.toLowerCase()));
  const tokens = text.split(/\s+/).filter(Boolean);

  return tokens.map((token, idx) => {
    const match = token.match(TOKEN_PUNCTUATION_RE);
    const lead = match?.[1] ?? "";
    const core = match?.[2] ?? token;
    const trail = match?.[3] ?? "";
    const isWrong = wrongSet.has(core.toLowerCase());

    return (
      <span key={`${idx}-${token}`}>
        {idx > 0 ? " " : ""}
        {lead}
        {isWrong ? (
          <span
            data-review-wrong="true"
            className="rounded bg-red-100 px-1 py-0.5 font-medium text-red-700"
          >
            {core}
          </span>
        ) : (
          <span>{core}</span>
        )}
        {trail}
      </span>
    );
  });
}

export function ReviewScreen({ sessionId, onReviewed }: ReviewScreenProps) {
  const [dueCards, setDueCards] = useState<ReviewCard[]>([]);
  const [upcomingCount, setUpcomingCount] = useState(0);
  const [nextDueAt, setNextDueAt] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [attemptResult, setAttemptResult] = useState<ReviewAttemptResult | null>(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    const data = await fetchDueReviews();
    if (data) {
      setDueCards(data.due_cards);
      setUpcomingCount(data.upcoming_count);
      setNextDueAt(data.next_due_at);
    }
    setLoading(false);
  }, []);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  const currentCard = dueCards[0] ?? null;

  const handleRecordingComplete = useCallback(
    async (audioBase64: string) => {
      if (!currentCard) return;
      setSubmitting(true);
      setError(null);
      try {
        const result = await submitReviewAttempt(currentCard.id, audioBase64, sessionId);
        setAttemptResult(result);
        if (result.updated_card) {
          const updated = result.updated_card;
          setDueCards((prev) => prev.map((c) => (c.id === updated.id ? updated : c)));
        }
        onReviewed?.();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not score review attempt.");
      } finally {
        setSubmitting(false);
      }
    },
    [currentCard, onReviewed, sessionId],
  );

  const recorder = useVoiceRecorder({
    onRecorded: handleRecordingComplete,
    onError: (err) => setError(err.message),
  });

  const goToNextCard = useCallback((keepForLater: boolean) => {
    setDueCards(([first, ...rest]) => (keepForLater ? [...rest, first] : rest));
    setAttemptResult(null);
    setError(null);
  }, []);

  const canAdvance = useMemo(
    () =>
      attemptResult !== null &&
      (attemptResult.outcome === "advanced" ||
        attemptResult.outcome === "completed" ||
        attemptResult.outcome === "stepped_back"),
    [attemptResult],
  );

  useRecordingShortcut({
    enabled: currentCard !== null && !submitting && !canAdvance,
    isRecording: recorder.isRecording,
    toggle: recorder.toggleRecording,
    cancel: recorder.cancelRecording,
  });

  return (
    <div className="flex-1 overflow-y-auto px-4 py-8 md:px-8">
      <div className="mx-auto flex max-w-2xl flex-col gap-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">Review</h2>
          {dueCards.length > 0 && (
            <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
              {dueCards.length} due
            </span>
          )}
        </div>

        {loading ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-500">
            Loading review flashcards…
          </div>
        ) : !currentCard ? (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <p className="text-base font-medium text-slate-900">
              No review flashcards due right now.
            </p>
            <p className="mt-2 text-sm text-slate-600">
              {upcomingCount > 0
                ? `${upcomingCount} upcoming scheduled ${upcomingCount === 1 ? "review" : "reviews"}${nextDueAt ? ` (next: ${formatWhen(nextDueAt)})` : ""}.`
                : "Practice new sentences in Chat to build your spaced review queue."}
            </p>
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <div className="flex items-center gap-2">
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                  {currentCard.topic}
                </span>
                <span className="rounded-full bg-blue-50 px-2.5 py-0.5 font-medium text-blue-700">
                  {currentCard.interval_label}
                </span>
              </div>
              <span>
                {currentCard.remaining_attempts_today} of {currentCard.max_attempts_per_day}{" "}
                attempts left today
              </span>
            </div>

            <p className="mt-4 text-xl leading-relaxed text-slate-900">
              {renderHighlightedSentence(currentCard.text, currentCard.wrong_words)}
            </p>

            <div className="mt-4 flex flex-wrap items-center gap-3">
              <VoiceRecordButton
                isRecording={recorder.isRecording}
                disabled={submitting || canAdvance}
                onToggle={recorder.toggleRecording}
                onCancel={recorder.cancelRecording}
                getLevel={recorder.getLevel}
                prominent
              />
              {attemptResult?.audio_path && (
                <ReplayButton audioPath={attemptResult.audio_path} />
              )}
              {canAdvance && (
                <button
                  type="button"
                  onClick={() => goToNextCard(false)}
                  className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
                >
                  Next card
                </button>
              )}
              {!canAdvance && dueCards.length > 1 && (
                <button
                  type="button"
                  disabled={submitting || recorder.isRecording}
                  onClick={() => goToNextCard(true)}
                  className="rounded-xl px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50"
                >
                  Skip for now
                </button>
              )}
            </div>

            {error && <p className="mt-3 text-sm text-red-700">{error}</p>}

            {attemptResult && (
              <div className="mt-4 flex flex-col gap-3">
                <div
                  className={`rounded-xl border px-4 py-3 text-sm ${
                    attemptResult.passed
                      ? "border-blue-200 bg-blue-50 text-blue-900"
                      : "border-red-200 bg-red-50 text-red-800"
                  }`}
                >
                  {attemptResult.feedback}
                </div>

                {attemptResult.words.length > 0 && (
                  <ScoredWordsStrip
                    words={attemptResult.words}
                    audioPath={attemptResult.audio_path}
                    sessionId={sessionId}
                  />
                )}

                {attemptResult.examples.length > 0 && (
                  <PronunciationExamples
                    examples={attemptResult.examples}
                    sessionId={sessionId}
                  />
                )}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
