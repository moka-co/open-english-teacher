import { postTutorEndpoint } from "./chat";

export interface ScoredWord {
  word: string;
  error: number | null;
  wrong: boolean;
  expected: string;
  heard: string;
}

export interface ReviewCard {
  id: number;
  topic: string;
  text: string;
  difficulty: "easy" | "medium" | "hard";
  wrong_words: string[];
  review_step: number;
  interval_label: string;
  next_review_at: string;
  attempts_today: number;
  max_attempts_per_day: number;
  remaining_attempts_today: number;
}

export interface ReviewQueuePayload {
  due_cards: ReviewCard[];
  upcoming_count: number;
  next_due_at: string | null;
}

export interface ReviewAttemptResult {
  card_id: number;
  passed: boolean;
  outcome: "advanced" | "completed" | "retry" | "stepped_back" | "unscored";
  feedback: string;
  audio_path: string;
  pronunciation_status: "checked" | "no_english" | "unavailable";
  words: ScoredWord[];
  examples: string[];
  attempt_today: number;
  remaining_attempts_today: number;
  updated_card: ReviewCard | null;
}

export async function fetchDueReviews(): Promise<ReviewQueuePayload | null> {
  try {
    const response = await fetch("/api/review/due");
    if (!response.ok) {
      return null;
    }
    const data = (await response.json()) as ReviewQueuePayload;
    if (!Array.isArray(data?.due_cards)) {
      return null;
    }
    return data;
  } catch {
    return null;
  }
}

export async function submitReviewAttempt(
  cardId: number,
  audioBase64: string,
  sessionId: number | null,
): Promise<ReviewAttemptResult> {
  return postTutorEndpoint<ReviewAttemptResult>(`/api/review/${cardId}/attempt`, {
    audio_base64: audioBase64,
    session_id: sessionId ?? undefined,
  });
}
