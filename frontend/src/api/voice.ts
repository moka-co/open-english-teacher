import { type ChatMessage, type ChatResponse, postTutorEndpoint } from "./chat";

interface VoiceChatResponse extends ChatResponse {
  transcript?: string | null;
  audio_path: string;
}

export function sendVoiceChat(
  audioBase64: string,
  messages: ChatMessage[],
  sessionId: number | null,
) {
  return postTutorEndpoint<VoiceChatResponse>("/api/voice/chat", {
    audio_base64: audioBase64,
    messages,
    session_id: sessionId ?? undefined,
  });
}

export async function transcribeVoice(audioBase64: string): Promise<string | null> {
  const data = await postTutorEndpoint<{ transcript?: string | null }>(
    "/api/voice/transcribe",
    { audio_base64: audioBase64 },
  );
  return data.transcript ?? null;
}
