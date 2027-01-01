import {
  ChatApiError,
  type ChatMessage,
  type ChatResponse,
  type WordScore,
  postTutorEndpoint,
} from "./chat";
import type { PracticeSelection } from "./practice";

export interface VoiceChatResponse extends ChatResponse {
  transcript?: string | null;
  audio_path: string;
  pronunciation_status?: "checked" | "no_english" | "unavailable";
  words?: WordScore[];
  practice_passed?: boolean;
  keep_practising?: string[];
}

export interface ModelsWarmupStatus {
  loading: boolean;
  step: string | null;
}

export type VoiceStreamProgress =
  | { type: "saved"; audio_path: string }
  | {
      type: "scored";
      pronunciation_status: "checked" | "no_english" | "unavailable";
      words: WordScore[];
      practice_passed?: boolean;
      keep_practising?: string[];
    };

export async function fetchModelsStatus(): Promise<ModelsWarmupStatus> {
  try {
    const response = await fetch("/api/status/models");
    if (!response.ok) {
      return { loading: false, step: null };
    }
    const data = (await response.json()) as Partial<ModelsWarmupStatus>;
    return {
      loading: Boolean(data?.loading),
      step: typeof data?.step === "string" ? data.step : null,
    };
  } catch {
    return { loading: false, step: null };
  }
}

export async function sendVoiceChat(
  audioBase64: string,
  messages: ChatMessage[],
  sessionId: number | null,
  selection?: PracticeSelection,
  onProgress?: (event: VoiceStreamProgress) => void,
): Promise<VoiceChatResponse> {
  let response: Response;
  try {
    response = await fetch("/api/voice/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        audio_base64: audioBase64,
        messages,
        session_id: sessionId ?? undefined,
        topic: selection?.topic || undefined,
        difficulty: selection?.difficulty || undefined,
        stream: true,
      }),
    });
  } catch {
    throw new ChatApiError(
      "Unable to reach the tutor right now.",
      "Check that the backend is running and OPENROUTER_API_KEY is configured in .env.",
    );
  }

  if (!response.ok) {
    let message = `Unable to reach the tutor right now. (HTTP ${response.status})`;
    let tip: string | undefined =
      "Check that the backend is running and OPENROUTER_API_KEY is configured in .env.";
    try {
      const payload = (await response.json()) as {
        detail?: { message?: string; tip?: string } | string;
      };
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
      // Keep fallback message and tip.
    }
    throw new ChatApiError(message, tip, response.status);
  }

  const contentType = response.headers?.get?.("content-type") ?? "";
  if (contentType.includes("application/x-ndjson") && response.body?.getReader) {
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let finalReply: VoiceChatResponse | null = null;

    const handleLine = (line: string) => {
      const trimmed = line.trim();
      if (!trimmed) {
        return;
      }
      const event = JSON.parse(trimmed) as
        | VoiceStreamProgress
        | ({ type: "reply" } & VoiceChatResponse)
        | {
            type: "error";
            status?: number;
            detail?: { message?: string; tip?: string } | string;
          };
      if (event.type === "saved" || event.type === "scored") {
        onProgress?.(event);
      } else if (event.type === "error") {
        const detail = event.detail;
        const message =
          typeof detail === "string"
            ? detail
            : detail?.message || "Unable to reach the tutor right now.";
        const tip = typeof detail === "object" ? detail?.tip : undefined;
        throw new ChatApiError(message, tip, event.status);
      } else if (event.type === "reply") {
        finalReply = event;
      }
    };

    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      buffer += decoder.decode(value, { stream: true });
      let newlineIdx = buffer.indexOf("\n");
      while (newlineIdx !== -1) {
        handleLine(buffer.slice(0, newlineIdx));
        buffer = buffer.slice(newlineIdx + 1);
        newlineIdx = buffer.indexOf("\n");
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) {
      handleLine(buffer);
    }
    if (!finalReply) {
      throw new ChatApiError(
        "Voice response ended unexpectedly.",
        "Please try recording again.",
      );
    }
    return finalReply;
  }

  return (await response.json()) as VoiceChatResponse;
}

export async function transcribeVoice(audioBase64: string): Promise<string | null> {
  const data = await postTutorEndpoint<{ transcript?: string | null }>(
    "/api/voice/transcribe",
    { audio_base64: audioBase64 },
  );
  return data.transcript ?? null;
}
