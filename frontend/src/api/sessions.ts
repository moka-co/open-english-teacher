import { ChatApiError, type ChatMessage } from "./chat";

export interface SessionSummary {
  id: number;
  title: string;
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
  let response: Response;
  try {
    response = await fetch(endpoint, { method });
  } catch {
    throw new ChatApiError(
      "Unable to reach conversation history.",
      "Check that the backend server is running.",
    );
  }

  if (!response.ok) {
    throw new ChatApiError(
      `Failed to update conversations (HTTP ${response.status}).`,
      "Check the backend server logs and try again.",
    );
  }

  return (await response.json()) as ActiveSessionPayload;
}

export async function fetchCurrentSession(): Promise<ActiveSessionPayload> {
  return requestSession("/api/sessions/current", "GET");
}

export async function activateSession(
  sessionId: number,
): Promise<ActiveSessionPayload> {
  return requestSession(`/api/sessions/${sessionId}/activate`, "POST");
}

export async function clearCurrentSession(): Promise<ActiveSessionPayload> {
  return requestSession("/api/sessions/clear", "POST");
}

export async function deleteSession(
  sessionId: number,
): Promise<ActiveSessionPayload> {
  return requestSession(`/api/sessions/${sessionId}`, "DELETE");
}

export async function deleteAllSessions(): Promise<ActiveSessionPayload> {
  return requestSession("/api/sessions", "DELETE");
}
