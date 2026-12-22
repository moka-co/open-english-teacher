import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { StatisticsScreen } from "./StatisticsScreen";

describe("StatisticsScreen", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("test_statistics_screen_when_loaded_displays_last_session_totals_topic_progress_and_missing_topics", async () => {
    // Arrange
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          last_session: {
            session_id: 1,
            title: "1 Jan, 10:00",
            started_at: "2026-01-01T10:00:00Z",
            ended_at: "2026-01-01T10:20:00Z",
            is_active: false,
            new_words_learned: 5,
            words_corrected: 3,
            minutes_active: 12.5,
          },
          current_session: {
            session_id: 2,
            title: "1 Jan, 10:30",
            started_at: "2026-01-01T10:30:00Z",
            ended_at: null,
            is_active: true,
            new_words_learned: 0,
            words_corrected: 0,
            minutes_active: 0.0,
          },
          totals: {
            total_sessions: 2,
            new_words_learned: 14,
            words_corrected: 6,
            minutes_active: 28.0,
            completed_topics: 1,
            total_topics: 2,
            missing_topics: 1,
            total_learned_sentences: 75,
            total_target_sentences: 120,
          },
          topics: [
            {
              topic: "sport",
              learned_sentences: 60,
              target_sentences: 60,
              remaining_sentences: 0,
              completed: true,
              easy_learned: 10,
              easy_target: 10,
              medium_learned: 20,
              medium_target: 20,
              hard_learned: 30,
              hard_target: 30,
            },
            {
              topic: "science",
              learned_sentences: 15,
              target_sentences: 60,
              remaining_sentences: 45,
              completed: false,
              easy_learned: 5,
              easy_target: 10,
              medium_learned: 5,
              medium_target: 20,
              hard_learned: 5,
              hard_target: 30,
            },
          ],
          missing_topics: ["science"],
          difficult_words: [
            {
              word: "thoroughly",
              phonemes: "θ ʌ ɹ ə l i",
              status: "wrong",
              times_wrong: 3,
            },
          ],
        }),
      }),
    );

    // Act
    const { container } = render(<StatisticsScreen />);

    // Assert
    expect(screen.getByRole("heading", { name: "Statistics" })).toBeInTheDocument();
    expect(await screen.findByText("5")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("12.5 min")).toBeInTheDocument();
    expect(screen.getByText("Sport")).toBeInTheDocument();
    expect(screen.getAllByText("Science").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("60 / 60")).toBeInTheDocument();
    expect(screen.getByText("15 / 60")).toBeInTheDocument();
    expect(screen.getByText("45 left")).toBeInTheDocument();
    expect(screen.getByText("thoroughly")).toBeInTheDocument();
    expect(screen.getByText("×3")).toBeInTheDocument();
    expect(container.innerHTML).not.toMatch(/\b(?:green|emerald|lime|teal)-/);
  });

  it("test_statistics_screen_when_no_closed_session_yet_shows_current_session_live_stats", async () => {
    // Arrange
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          last_session: null,
          current_session: {
            session_id: 1,
            title: "1 Jan, 10:30",
            started_at: "2026-01-01T10:30:00Z",
            ended_at: null,
            is_active: true,
            new_words_learned: 2,
            words_corrected: 1,
            minutes_active: 4.2,
          },
          totals: {
            total_sessions: 1,
            new_words_learned: 2,
            words_corrected: 1,
            minutes_active: 4.2,
            completed_topics: 0,
            total_topics: 1,
            missing_topics: 1,
            total_learned_sentences: 0,
            total_target_sentences: 60,
          },
          topics: [
            {
              topic: "sport",
              learned_sentences: 0,
              target_sentences: 60,
              remaining_sentences: 60,
              completed: false,
              easy_learned: 0,
              easy_target: 10,
              medium_learned: 0,
              medium_target: 20,
              hard_learned: 0,
              hard_target: 30,
            },
          ],
          missing_topics: ["sport"],
          difficult_words: [],
        }),
      }),
    );

    // Act
    render(<StatisticsScreen />);

    // Assert
    expect(await screen.findByText("Current session")).toBeInTheDocument();
    expect(screen.getAllByText("2").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("1").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("4.2 min").length).toBeGreaterThanOrEqual(1);
  });

  it("test_statistics_screen_when_data_controls_used_updates_settings_and_deletes_data", async () => {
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
    render(<StatisticsScreen onDataDeleted={onDataDeleted} />);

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
