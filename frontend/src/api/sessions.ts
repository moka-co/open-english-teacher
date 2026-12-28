import { ChatApiError, type ChatMessage } from "./chat";

export interface SessionSummary {
  id: number;
  title: string;
  /** Theme of the first practice sentence, when the chat has one. */
  topic?: string | null;
  started_at: string;
  ended_at: string | null;
  minutes_active: number | null;
  message_count: number;
}

export interface ActiveSessionPayload {
  session: SessionSummary;
  messages: ChatMessage[];
  sessions: SessionSummary[];
}

async function requestSession(
  endpoint: string,
  method: "GET" | "POST" | "DELETE",
): Promise<ActiveSessionPayload> {
  const response = await fetch(endpoint, { method }).catch(() => {
    throw new ChatApiError(
      "Unable to reach conversation history.",
      "Check that the backend server is running.",
    );
  });

  if (!response.ok) {
    throw new ChatApiError(
      `Failed to update conversations (HTTP ${response.status}).`,
      "Check the backend server logs and try again.",
      response.status,
    );
  }

  return (await response.json()) as ActiveSessionPayload;
}

export const fetchCurrentSession = () =>
  requestSession("/api/sessions/current", "GET");

export const activateSession = (sessionId: number) =>
  requestSession(`/api/sessions/${sessionId}/activate`, "POST");

export const clearCurrentSession = () =>
  requestSession("/api/sessions/clear", "POST");

export const deleteSession = (sessionId: number) =>
  requestSession(`/api/sessions/${sessionId}`, "DELETE");

export const deleteAllSessions = () => requestSession("/api/sessions", "DELETE");
