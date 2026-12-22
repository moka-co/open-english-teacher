import {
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
}

export function sendVoiceChat(
  audioBase64: string,
  messages: ChatMessage[],
  sessionId: number | null,
  selection?: PracticeSelection,
) {
  return postTutorEndpoint<VoiceChatResponse>("/api/voice/chat", {
    audio_base64: audioBase64,
    messages,
    session_id: sessionId ?? undefined,
    topic: selection?.topic || undefined,
    difficulty: selection?.difficulty || undefined,
  });
}

export async function transcribeVoice(audioBase64: string): Promise<string | null> {
  const data = await postTutorEndpoint<{ transcript?: string | null }>(
    "/api/voice/transcribe",
    { audio_base64: audioBase64 },
  );
  return data.transcript ?? null;
}
