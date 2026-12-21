import { type ChatMessage, postTutorEndpoint } from "./chat";

export interface VoiceChatResponse {
  reply: string;
  audio_path: string;
  model: string;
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
