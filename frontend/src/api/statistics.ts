export interface SessionStatsSummary {
  session_id: number;
  title: string;
  started_at: string;
  ended_at: string | null;
  is_active: boolean;
  new_words_learned: number;
  words_corrected: number;
  minutes_active: number;
}

export interface OverallStatsSummary {
  total_sessions: number;
  new_words_learned: number;
  words_corrected: number;
  minutes_active: number;
  completed_topics: number;
  total_topics: number;
  missing_topics: number;
  total_learned_sentences: number;
  total_target_sentences: number;
  new_sentences_this_week?: number;
}

export interface TopicProgressItem {
  topic: string;
  learned_sentences: number;
  target_sentences: number;
  remaining_sentences: number;
  completed: boolean;
  easy_learned: number;
  easy_target: number;
  medium_learned: number;
  medium_target: number;
  hard_learned: number;
  hard_target: number;
}

export interface DifficultWordItem {
  word: string;
  phonemes: string;
  status: "unseen" | "learned" | "wrong" | "corrected";
  times_wrong: number;
}

export interface StatisticsPayload {
  last_session: SessionStatsSummary | null;
  current_session: SessionStatsSummary | null;
  totals: OverallStatsSummary;
  topics: TopicProgressItem[];
  missing_topics: string[];
  difficult_words: DifficultWordItem[];
}

export function formatActiveMinutes(minutes: number): string {
  if (minutes <= 0) {
    return "0 min";
  }
  return `${Number(minutes.toFixed(1))} min`;
}

export async function fetchStatistics(): Promise<StatisticsPayload | null> {
  try {
    const response = await fetch("/api/statistics");
    if (!response.ok) {
      return null;
    }
    const data: unknown = await response.json();
    if (
      !data ||
      typeof data !== "object" ||
      !("topics" in data) ||
      !Array.isArray(data.topics) ||
      !("totals" in data) ||
      !data.totals
    ) {
      return null;
    }
    return data as StatisticsPayload;
  } catch {
    return null;
  }
}
