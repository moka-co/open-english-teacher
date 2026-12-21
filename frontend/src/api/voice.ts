import { type ChatMessage, postTutorEndpoint } from "./chat";

export interface VoiceChatResponse {
  reply: string;
  transcript?: string | null;
  audio_path: string;
  model: string;
  examples?: string[];
}

export async function sendVoiceChat(
  audioBase64: string,
  messages: ChatMessage[],
  sessionId?: number | null,
): Promise<VoiceChatResponse> {
  return postTutorEndpoint<VoiceChatResponse>("/api/voice/chat", {
    audio_base64: audioBase64,
    messages,
    ...(sessionId !== undefined && sessionId !== null
      ? { session_id: sessionId }
      : {}),
  });
}

export async function transcribeVoice(audioBase64: string): Promise<string | null> {
  const data = await postTutorEndpoint<{ transcript?: string | null }>(
    "/api/voice/transcribe",
    { audio_base64: audioBase64 },
  );
  return data.transcript ?? null;
}
