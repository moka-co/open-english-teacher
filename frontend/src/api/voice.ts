import { type ChatMessage, postTutorEndpoint } from "./chat";

export interface VoiceChatResponse {
  reply: string;
  audio_path: string;
  model: string;
}

export async function sendVoiceChat(
  audioBase64: string,
  messages: ChatMessage[],
): Promise<VoiceChatResponse> {
  return postTutorEndpoint<VoiceChatResponse>("/api/voice/chat", {
    audio_base64: audioBase64,
    messages,
  });
}
