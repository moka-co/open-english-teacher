export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  role: ChatRole;
  content: string;
  /** Set on spoken turns, so the student can replay the recording. */
  audio_path?: string;
  /** British English pronunciation examples extracted from tutor replies. */
  examples?: string[];
}

export interface ChatResponse {
  reply: string;
  model: string;
  session_id?: number | null;
  examples?: string[];
}

interface ChatErrorPayload {
  detail?:
    | {
        message?: string;
        tip?: string;
      }
    | string;
}

export class ChatApiError extends Error {
  tip?: string;

  constructor(message: string, tip?: string) {
    super(message);
    this.name = "ChatApiError";
    this.tip = tip;
  }
}

const DEFAULT_ERROR_MESSAGE = "Unable to reach the tutor right now.";
const DEFAULT_ERROR_TIP =
  "Check that the backend is running and OPENROUTER_API_KEY is configured in .env.";

export async function postTutorEndpoint<TResponse = ChatResponse>(
  endpoint: string,
  body?: unknown,
): Promise<TResponse> {
  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });
  } catch {
    throw new ChatApiError(DEFAULT_ERROR_MESSAGE, DEFAULT_ERROR_TIP);
  }

  if (!response.ok) {
    let message = `${DEFAULT_ERROR_MESSAGE} (HTTP ${response.status})`;
    let tip: string | undefined = DEFAULT_ERROR_TIP;

    try {
      const payload = (await response.json()) as ChatErrorPayload;
      if (typeof payload.detail === "string" && payload.detail.trim()) {
        message = payload.detail;
      } else if (payload.detail && typeof payload.detail === "object") {
        if (payload.detail.message?.trim()) {
          message = payload.detail.message;
        }
        if (payload.detail.tip?.trim()) {
          tip = payload.detail.tip;
        }
      }
    } catch {
      // Keep fallback message and tip when error response is not valid JSON.
    }

    throw new ChatApiError(message, tip);
  }

  return (await response.json()) as TResponse;
}

export async function sendChatMessages(
  messages: ChatMessage[],
  sessionId?: number | null,
): Promise<ChatResponse> {
  return postTutorEndpoint("/api/chat", {
    messages,
    ...(sessionId !== undefined && sessionId !== null
      ? { session_id: sessionId }
      : {}),
  });
}
