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
