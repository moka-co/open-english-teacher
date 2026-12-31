import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { resetPlaybackCoordinator } from "../audio/playbackCoordinator";
import { PronunciationExamples } from "./PronunciationExamples";
import { ReplayButton } from "./ReplayButton";

function stubAudio() {
  const players: FakeAudio[] = [];
  class FakeAudio {
    onended: (() => void) | null = null;
    onerror: (() => void) | null = null;
    onplaying: (() => void) | null = null;
    play = vi.fn().mockResolvedValue(undefined);
    pause = vi.fn();
    constructor(public src: string) {
      players.push(this);
    }
  }
  vi.stubGlobal("Audio", FakeAudio);
  return players;
}

afterEach(() => {
  cleanup();
  resetPlaybackCoordinator();
  vi.unstubAllGlobals();
});

test("test_pronunciation_examples_when_word_clicked_plays_pronounce_endpoint", () => {
  // Arrange
  const players = stubAudio();
  render(<PronunciationExamples examples={["thought"]} sessionId={7} />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Pronounce thought" }));

  // Assert
  expect(players).toHaveLength(1);
  expect(players[0].src).toBe("/api/voice/pronounce?text=thought&session_id=7");
  expect(players[0].play).toHaveBeenCalled();
  expect(
    screen.getByRole("button", { name: "Stop pronunciation of thought" }),
  ).toBeVisible();
});

test("test_pronunciation_examples_when_phrase_play_clicked_plays_full_phrase", () => {
  // Arrange
  const players = stubAudio();
  const phrase = "Could you check, please?";
  render(<PronunciationExamples examples={[phrase]} />);

  // Act
  fireEvent.click(
    screen.getByRole("button", { name: `Pronounce phrase: ${phrase}` }),
  );

  // Assert
  expect(players).toHaveLength(1);
  expect(players[0].src).toBe(
    `/api/voice/pronounce?text=${encodeURIComponent(phrase)}`,
  );
  expect(players[0].play).toHaveBeenCalled();
  expect(
    screen.getByRole("button", { name: "Stop pronunciation" }),
  ).toBeVisible();
});

test("test_pronunciation_examples_when_word_inside_phrase_clicked_plays_single_word", () => {
  // Arrange
  const players = stubAudio();
  render(<PronunciationExamples examples={["Could you check, please?"]} />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Pronounce word: check" }));

  // Assert
  expect(players).toHaveLength(1);
  expect(players[0].src).toBe("/api/voice/pronounce?text=check");
  expect(players[0].play).toHaveBeenCalled();
});

test("test_pronunciation_examples_when_replay_button_or_second_example_clicked_stops_previous_audio", () => {
  // Arrange
  const players = stubAudio();
  render(
    <>
      <ReplayButton audioPath="audio/20261221T170000Z_12345678.wav" />
      <PronunciationExamples examples={["thought", "schedule"]} />
    </>,
  );

  // Act 1: play TTS word, then click second TTS word
  fireEvent.click(screen.getByRole("button", { name: "Pronounce thought" }));
  fireEvent.click(screen.getByRole("button", { name: "Pronounce schedule" }));

  // Assert 1
  expect(players[0].pause).toHaveBeenCalled();
  expect(
    screen.queryByRole("button", { name: "Stop pronunciation of thought" }),
  ).toBeNull();
  expect(
    screen.getByRole("button", { name: "Stop pronunciation of schedule" }),
  ).toBeVisible();

  // Act 2: play user recording via ReplayButton
  fireEvent.click(screen.getByRole("button", { name: "Replay recording" }));

  // Assert 2
  expect(players[1].pause).toHaveBeenCalled();
  expect(
    screen.queryByRole("button", { name: "Stop pronunciation of schedule" }),
  ).toBeNull();
  expect(screen.getByRole("button", { name: "Stop replay" })).toBeVisible();
});

test("test_pronunciation_examples_when_playback_fails_shows_unavailable_status", async () => {
  // Arrange
  const players = stubAudio();
  render(<PronunciationExamples examples={["thought"]} />);
  fireEvent.click(screen.getByRole("button", { name: "Pronounce thought" }));

  // Act
  act(() => {
    players[0].onerror?.();
  });

  // Assert
  expect(await screen.findByRole("status")).toHaveTextContent(
    "Pronunciation unavailable",
  );
  expect(
    screen.getByRole("button", { name: "Pronounce thought" }),
  ).toBeVisible();
});

test("test_pronunciation_examples_when_clicked_shows_spinner_without_extra_text_until_onplaying_fires", () => {
  // Arrange
  const players = stubAudio();
  render(
    <PronunciationExamples examples={["thought", "Could you check, please?"]} />,
  );

  // Act 1: click single word
  fireEvent.click(screen.getByRole("button", { name: "Pronounce thought" }));

  // Assert 1: spinner shown, no extra text added
  const wordBtn = screen.getByRole("button", {
    name: "Stop pronunciation of thought",
  });
  expect(wordBtn.textContent).toBe("thought");
  expect(wordBtn.querySelector('[data-icon="spinner"]')).not.toBeNull();
  expect(wordBtn.querySelector('[data-icon="stop"]')).toBeNull();

  // Act 1b: audio starts playing
  act(() => {
    players[0].onplaying?.();
  });

  // Assert 1b: stop icon replaces spinner
  expect(wordBtn.querySelector('[data-icon="stop"]')).not.toBeNull();
  expect(wordBtn.querySelector('[data-icon="spinner"]')).toBeNull();

  // Act 2: click word inside phrase
  const innerWordBtn = screen.getByRole("button", {
    name: "Pronounce word: check",
  });
  fireEvent.click(innerWordBtn);

  // Assert 2: spinner shown inside phrase word button, no extra text added
  expect(innerWordBtn.textContent).toBe("check");
  expect(innerWordBtn.querySelector('[data-icon="spinner"]')).not.toBeNull();

  act(() => {
    players[1].onplaying?.();
  });
  expect(innerWordBtn.querySelector('[data-icon="spinner"]')).toBeNull();
});

test("test_pronunciation_examples_when_highlighted_words_given_styles_soft_red_and_plays_on_click", () => {
  // Arrange
  const players = stubAudio();
  render(
    <PronunciationExamples
      examples={["Although we booked front-row seats, we rested."]}
      highlightedWords={new Set(["although", "front"])}
      sessionId={3}
      large
    />,
  );

  const althoughBtn = screen.getByRole("button", { name: "Pronounce word: Although" });
  const frontBtn = screen.getByRole("button", { name: "Pronounce word: front" });
  const rowBtn = screen.getByRole("button", { name: "Pronounce word: row" });

  // Act
  fireEvent.click(althoughBtn);
  fireEvent.click(frontBtn);
  fireEvent.click(rowBtn);

  // Assert
  expect(althoughBtn).toHaveAttribute("data-review-wrong", "true");
  expect(althoughBtn).toHaveClass("bg-red-100", "text-red-700");
  expect(frontBtn).toHaveAttribute("data-review-wrong", "true");
  expect(frontBtn).toHaveClass("bg-red-100", "text-red-700");
  expect(rowBtn).not.toHaveAttribute("data-review-wrong");
  expect(rowBtn.className).not.toMatch(/red/);

  expect(players).toHaveLength(3);
  expect(players.map((p) => p.src)).toEqual([
    "/api/voice/pronounce?text=Although&session_id=3",
    "/api/voice/pronounce?text=front&session_id=3",
    "/api/voice/pronounce?text=row&session_id=3",
  ]);
});
