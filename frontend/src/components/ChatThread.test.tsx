import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { ChatThread } from "./ChatThread";

afterEach(() => {
  cleanup();
});

test("test_chat_thread_when_user_message_has_audio_places_replay_button_to_left_of_bubble", () => {
  // Arrange
  const messages = [
    {
      role: "user" as const,
      content: "In my opinion, learning",
      audio_path: "audio/20261221T170000Z_12345678.wav",
    },
  ];

  // Act
  render(<ChatThread messages={messages} isLoading={false} error={null} />);
  const replayButton = screen.getByRole("button", { name: "Replay recording" });
  const bubble = screen.getByText("In my opinion, learning");
  const row = bubble.parentElement;

  // Assert
  expect(row).not.toBeNull();
  expect(row?.contains(replayButton)).toBe(true);
  expect(
    replayButton.compareDocumentPosition(bubble) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
});
