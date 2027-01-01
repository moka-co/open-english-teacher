import type { PracticeSelection } from "./practice";

export interface WordScore {
  word: string;
  error: number | null;
  wrong: boolean;
  expected: string;
  heard: string;
  /** Phrase to play instead of the word alone, for small words such as "a". */
  example?: string | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  /** Set on spoken turns, so the student can replay the recording. */
  audio_path?: string;
  /** Temporary local WAV URL for immediate replay before the server path arrives. */
  audio_url?: string;
  /** British English pronunciation examples extracted from tutor replies. */
  examples?: string[];
  /** Per-word pronunciation scores for spoken user turns. */
  words?: WordScore[];
  /** True when this reading passed the active practice sentence. */
  practice_passed?: boolean;
  /** Words from the best full reading to keep practising on a Try-3 pass. */
  keep_practising?: string[];
}

export interface ChatResponse {
  reply: string;
  model: string;
  session_id?: number | null;
  examples?: string[];
}

export interface ChatErrorState {
  message: string;
  tip?: string;
}

export class ChatApiError extends Error {
  constructor(message: string, public tip?: string, public status?: number) {
    super(message);
    this.name = "ChatApiError";
  }
}

const DEFAULT_ERROR_MESSAGE = "Unable to reach the tutor right now.";
const DEFAULT_ERROR_TIP =
  "Check that the backend is running and OPENROUTER_API_KEY is configured in .env.";

export async function postTutorEndpoint<TResponse>(
  endpoint: string,
  body: unknown,
): Promise<TResponse> {
  const response = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  }).catch(() => {
    throw new ChatApiError(DEFAULT_ERROR_MESSAGE, DEFAULT_ERROR_TIP);
  });

  if (!response.ok) {
    let message = `${DEFAULT_ERROR_MESSAGE} (HTTP ${response.status})`;
    let tip = DEFAULT_ERROR_TIP;
    try {
      const { detail } = (await response.json()) as {
        detail?: Partial<ChatErrorState> | string;
      };
      const parsed: Partial<ChatErrorState> | undefined =
        typeof detail === "string" ? { message: detail } : detail;
      if (parsed?.message?.trim()) {
        message = parsed.message;
      }
      if (parsed?.tip?.trim()) {
        tip = parsed.tip;
      }
    } catch {
      // Keep fallback message and tip when error response is not valid JSON.
    }
    throw new ChatApiError(message, tip, response.status);
  }

  return (await response.json()) as TResponse;
}

export function sendChatMessages(
  messages: ChatMessage[],
  sessionId: number | null,
  selection?: PracticeSelection,
  focusWords?: string[],
) {
  return postTutorEndpoint<ChatResponse>("/api/chat", {
    messages,
    session_id: sessionId ?? undefined,
    topic: selection?.topic || undefined,
    difficulty: selection?.difficulty || undefined,
    focus_words: focusWords?.length ? focusWords : undefined,
  });
}
