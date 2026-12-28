import { useState } from "react";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ReviewScreen } from "./ReviewScreen";

vi.mock("../audio/useVoiceRecorder", () => ({
  useVoiceRecorder: ({
    onRecorded,
  }: {
    onRecorded: (audioBase64: string) => void | Promise<void>;
  }) => {
    const [isRecording, setIsRecording] = useState(false);
    return {
      isRecording,
      startRecording: async () => setIsRecording(true),
      toggleRecording: () => {
        if (!isRecording) {
          setIsRecording(true);
        } else {
          setIsRecording(false);
          void onRecorded("ZmFrZQ==");
        }
      },
    };
  },
}));

function stubMicrophone() {}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ReviewScreen", () => {
  it("test_review_screen_when_no_cards_due_displays_empty_state_and_upcoming_count", async () => {
    // Arrange
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          due_cards: [],
          upcoming_count: 2,
          next_due_at: "2026-12-23T09:00:00Z",
        }),
      }),
    );

    // Act
    render(<ReviewScreen sessionId={1} />);

    // Assert
    expect(await screen.findByRole("heading", { name: "Review" })).toBeInTheDocument();
    expect(await screen.findByText("No review flashcards due right now.")).toBeInTheDocument();
    expect(screen.getByText(/2/)).toBeInTheDocument();
    expect(screen.queryByText(/2026-12-23T/)).toBeNull();
  });

  it("test_review_screen_when_due_card_loaded_highlights_wrong_words_in_soft_red_without_green", async () => {
    // Arrange
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          due_cards: [
            {
              id: 1,
              topic: "travel and holidays",
              text: "The ship sailed across the quiet bay.",
              difficulty: "easy",
              wrong_words: ["ship", "quiet"],
              review_step: 0,
              interval_label: "24 hours",
              next_review_at: "2026-12-22T09:00:00Z",
              attempts_today: 0,
              max_attempts_per_day: 3,
              remaining_attempts_today: 3,
            },
          ],
          upcoming_count: 0,
          next_due_at: null,
        }),
      }),
    );

    // Act
    const { container } = render(<ReviewScreen sessionId={1} />);

    // Assert
    const wrongSpans = await waitFor(() => {
      const spans = container.querySelectorAll('[data-review-wrong="true"]');
      expect(spans.length).toBe(2);
      return spans;
    });
    expect(wrongSpans[0]).toHaveTextContent("ship");
    expect(wrongSpans[0]).toHaveClass("bg-red-100", "text-red-700");
    expect(wrongSpans[1]).toHaveTextContent("quiet");
    expect(wrongSpans[1]).toHaveClass("bg-red-100", "text-red-700");

    expect(screen.getByText("24 hours")).toBeInTheDocument();
    expect(screen.getByText(/3 of 3 attempts left today/i)).toBeInTheDocument();
    expect(container.innerHTML).not.toMatch(/green|emerald|lime|teal/);
  });

  it("test_review_screen_when_card_read_aloud_and_passed_shows_blue_verdict_and_advances_on_next", async () => {
    // Arrange
    stubMicrophone();
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          due_cards: [
            {
              id: 1,
              topic: "travel and holidays",
              text: "The ship sailed across the quiet bay.",
              difficulty: "easy",
              wrong_words: ["ship"],
              review_step: 0,
              interval_label: "24 hours",
              next_review_at: "2026-12-22T09:00:00Z",
              attempts_today: 0,
              max_attempts_per_day: 3,
              remaining_attempts_today: 3,
            },
            {
              id: 2,
              topic: "food and drink",
              text: "Fresh bread smells wonderful.",
              difficulty: "easy",
              wrong_words: ["bread"],
              review_step: 1,
              interval_label: "48 hours",
              next_review_at: "2026-12-22T09:05:00Z",
              attempts_today: 0,
              max_attempts_per_day: 3,
              remaining_attempts_today: 3,
            },
          ],
          upcoming_count: 0,
          next_due_at: null,
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          card_id: 1,
          passed: true,
          outcome: "advanced",
          feedback: "Right — every word was pronounced clearly! Next review in 48 hours.",
          audio_path: "audio/20261222T090000Z_11112222.wav",
          pronunciation_status: "checked",
          words: [],
          examples: ["The ship sailed across the quiet bay."],
          attempt_today: 1,
          remaining_attempts_today: 0,
          updated_card: null,
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    render(<ReviewScreen sessionId={1} />);
    await screen.findByText("24 hours");
    fireEvent.click(screen.getByRole("button", { name: "Skip for now" }));
    expect(screen.getByText("48 hours")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Skip for now" }));
    expect(screen.getByText("24 hours")).toBeInTheDocument();

    // Act
    fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
    const stopButton = await screen.findByRole("button", { name: "Stop recording" });
    fireEvent.click(stopButton);

    // Assert
    const verdict = await screen.findByText(
      "Right — every word was pronounced clearly! Next review in 48 hours.",
    );
    expect(verdict.closest("div")).toHaveClass("bg-blue-50");

    const nextButton = await screen.findByRole("button", { name: "Next card" });
    fireEvent.click(nextButton);
    expect(await screen.findByText("48 hours")).toBeInTheDocument();
  });

  it("test_review_screen_when_attempt_needs_retry_updates_remaining_attempts_and_shows_scored_words", async () => {
    // Arrange
    stubMicrophone();
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          due_cards: [
            {
              id: 1,
              topic: "travel and holidays",
              text: "The ship sailed.",
              difficulty: "easy",
              wrong_words: ["ship"],
              review_step: 0,
              interval_label: "24 hours",
              next_review_at: "2026-12-22T09:00:00Z",
              attempts_today: 0,
              max_attempts_per_day: 3,
              remaining_attempts_today: 3,
            },
          ],
          upcoming_count: 0,
          next_due_at: null,
        }),
      })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          card_id: 1,
          passed: false,
          outcome: "retry",
          feedback: "Almost there — check ship. You have 2 attempts left today.",
          audio_path: "audio/20261222T090000Z_11112222.wav",
          pronunciation_status: "checked",
          words: [
            { word: "the", expected_phonemes: "ðə", heard_phonemes: "ðə", similarity: 0.95, wrong: false },
            { word: "ship", expected_phonemes: "ʃɪp", heard_phonemes: "sɪp", similarity: 0.4, wrong: true },
            { word: "sailed", expected_phonemes: "seɪld", heard_phonemes: "seɪld", similarity: 0.95, wrong: false },
          ],
          examples: ["The ship sailed.", "ship"],
          attempt_today: 1,
          remaining_attempts_today: 2,
          updated_card: {
            id: 1,
            topic: "travel and holidays",
            text: "The ship sailed.",
            difficulty: "easy",
            wrong_words: ["ship"],
            review_step: 0,
            interval_label: "24 hours",
            next_review_at: "2026-12-22T09:00:00Z",
            attempts_today: 1,
            max_attempts_per_day: 3,
            remaining_attempts_today: 2,
          },
        }),
      });
    vi.stubGlobal("fetch", fetchMock);

    const { container } = render(<ReviewScreen sessionId={1} />);
    await screen.findByText("24 hours");

    // Act
    fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
    const stopButton = await screen.findByRole("button", { name: "Stop recording" });
    fireEvent.click(stopButton);

    // Assert
    expect(
      await screen.findByText("Almost there — check ship. You have 2 attempts left today."),
    ).toBeInTheDocument();
    expect(screen.getByText(/2 of 3 attempts left today/i)).toBeInTheDocument();
    const wrongScored = container.querySelector('[data-word-wrong="true"]');
    expect(wrongScored).toBeInTheDocument();
    expect(wrongScored).toHaveTextContent("ship");
  });
});
