export function logUserAction(
  action: string,
  metadata: Record<string, unknown> = {},
  sessionId: number | null = null,
): void {
  if (typeof fetch !== "function") {
    return;
  }
  void fetch("/api/events/action", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      action,
      session_id: sessionId,
      metadata,
    }),
  }).catch(() => {
    // Logging must never block or break user interaction.
  });
}
