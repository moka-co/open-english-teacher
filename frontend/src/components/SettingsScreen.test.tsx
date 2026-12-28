import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SettingsScreen } from "./SettingsScreen";

describe("SettingsScreen", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("test_settings_screen_when_data_controls_used_updates_settings_and_deletes_data", async () => {
    // Arrange
    const onDataDeleted = vi.fn();
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/statistics") {
        return new Response(
          JSON.stringify({
            last_session: null,
            current_session: null,
            totals: {
              total_sessions: 0,
              new_words_learned: 0,
              words_corrected: 0,
              minutes_active: 0,
              completed_topics: 0,
              total_topics: 1,
              missing_topics: 1,
              total_learned_sentences: 0,
              total_target_sentences: 60,
            },
            topics: [],
            missing_topics: ["sport"],
            difficult_words: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url === "/api/user/settings" && (!init?.method || init.method === "GET")) {
        return new Response(
          JSON.stringify({ native_language: "italian", keep_data: true }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url === "/api/user/settings" && init?.method === "PATCH") {
        return new Response(
          JSON.stringify({ native_language: "italian", keep_data: false }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url === "/api/user/delete-data") {
        return new Response(
          JSON.stringify({
            session: {
              id: 2,
              title: "1 Jan, 10:00",
              started_at: "2026-01-01T10:00:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 0,
            },
            messages: [],
            sessions: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<SettingsScreen onDataDeleted={onDataDeleted} />);

    // Act
    const keepDataSelect = await screen.findByLabelText("Keep my data");
    fireEvent.change(keepDataSelect, { target: { value: "no" } });

    // Assert
    expect(await screen.findByText("Preferences saved.")).toBeInTheDocument();

    // Act
    fireEvent.click(screen.getByRole("button", { name: "Delete my data" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm delete my data" }));

    // Assert
    expect(await screen.findByText("All personal data deleted.")).toBeInTheDocument();
    expect(onDataDeleted).toHaveBeenCalledTimes(1);
  });
});
