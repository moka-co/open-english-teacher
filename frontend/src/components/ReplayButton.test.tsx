import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { ReplayButton } from "./ReplayButton";

const AUDIO_PATH = "audio/20261221T170000Z_12345678.wav";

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
  vi.unstubAllGlobals();
});

test("test_replay_button_when_clicked_plays_the_recording", () => {
  // Arrange
  const players = stubAudio();
  render(<ReplayButton audioPath={AUDIO_PATH} />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Replay recording" }));

  // Assert
  expect(players[0].src).toBe(
    "/api/voice/recordings/20261221T170000Z_12345678.wav",
  );
  expect(players[0].play).toHaveBeenCalled();
  expect(screen.getByRole("button", { name: "Stop replay" })).toBeVisible();
});

test("test_replay_button_when_clicked_while_playing_stops", () => {
  // Arrange
  const players = stubAudio();
  render(<ReplayButton audioPath={AUDIO_PATH} />);
  fireEvent.click(screen.getByRole("button", { name: "Replay recording" }));

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Stop replay" }));

  // Assert
  expect(players[0].pause).toHaveBeenCalled();
  expect(
    screen.getByRole("button", { name: "Replay recording" }),
  ).toBeVisible();
});

test("test_replay_button_when_playback_fails_says_recording_unavailable", async () => {
  // Arrange
  const players = stubAudio();
  render(<ReplayButton audioPath={AUDIO_PATH} />);
  fireEvent.click(screen.getByRole("button", { name: "Replay recording" }));

  // Act
  players[0].onerror?.();

  // Assert
  expect(await screen.findByText("Recording unavailable")).toBeVisible();
});

test("test_replay_button_when_second_recording_played_stops_the_first", () => {
  // Arrange
  const players = stubAudio();
  render(
    <>
      <ReplayButton audioPath={AUDIO_PATH} />
      <ReplayButton audioPath="audio/20261221T170100Z_87654321.wav" />
    </>,
  );
  const [first, second] = screen.getAllByRole("button", {
    name: "Replay recording",
  });
  fireEvent.click(first);

  // Act
  fireEvent.click(second);

  // Assert
  expect(players[0].pause).toHaveBeenCalled();
  expect(screen.getAllByRole("button", { name: "Stop replay" })).toHaveLength(1);
});

test("test_replay_button_when_rendered_shows_minimal_gray_icon_without_label", () => {
  // Arrange
  render(<ReplayButton audioPath={AUDIO_PATH} />);

  // Act
  const button = screen.getByRole("button", { name: "Replay recording" });

  // Assert
  expect(button.textContent).toBe("");
  expect(button.querySelector("svg")).not.toBeNull();
  expect(button.className).toMatch(/text-slate-/);
  expect(button.className).not.toMatch(/blue/);
});

test("test_replay_button_when_given_local_audio_url_plays_immediately_and_shows_spinner_until_playing", () => {
  // Arrange
  const players = stubAudio();
  render(<ReplayButton audioUrl="data:audio/wav;base64,AAAA" />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Replay recording" }));

  // Assert: spinner shown with no extra text until onplaying fires
  const stopBtn = screen.getByRole("button", { name: "Stop replay" });
  expect(players[0].src).toBe("data:audio/wav;base64,AAAA");
  expect(stopBtn.textContent).toBe("");
  expect(stopBtn.querySelector('[data-icon="spinner"]')).not.toBeNull();

  act(() => {
    players[0].onplaying?.();
  });
  expect(stopBtn.querySelector('[data-icon="stop"]')).not.toBeNull();
  expect(stopBtn.querySelector('[data-icon="spinner"]')).toBeNull();
});
