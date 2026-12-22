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

test("test_chat_thread_when_assistant_message_has_examples_renders_examples_strip_below_bubble", () => {
  // Arrange
  const messages = [
    {
      role: "assistant" as const,
      content: 'Try reading: "Could you check, please?"',
      examples: ["Could you check, please?", "thought"],
    },
  ];

  // Act
  render(<ChatThread messages={messages} isLoading={false} error={null} />);
  const bubble = screen.getByText('Try reading: "Could you check, please?"');
  const wordButton = screen.getByRole("button", { name: "Pronounce thought" });
  const phraseButton = screen.getByRole("button", {
    name: "Pronounce phrase: Could you check, please?",
  });

  // Assert
  expect(wordButton).toBeVisible();
  expect(phraseButton).toBeVisible();
  expect(
    bubble.compareDocumentPosition(phraseButton) &
      Node.DOCUMENT_POSITION_FOLLOWING,
  ).toBeTruthy();
});

test("test_chat_thread_when_user_message_has_scored_words_highlights_active_block_grey_and_wrong_words_soft_red", () => {
  // Arrange
  const words = Array.from({ length: 12 }, (_, index) => ({
    word: `word${index}`,
    error: index === 1 || index === 2 || index === 10 ? 0.8 : 0.0,
    wrong: index === 1 || index === 2 || index === 10,
    expected: `exp${index}`,
    heard: index === 1 || index === 2 || index === 10 ? `hrd${index}` : `exp${index}`,
  }));

  // Act
  const { container } = render(
    <ChatThread
      messages={[{ role: "user", content: "🎤 Voice message", words }]}
      isLoading={false}
      error={null}
    />,
  );

  // Assert
  expect(screen.getByLabelText("Pronunciation word scores")).toBeVisible();
  const activeBlock = container.querySelector('[data-active-block="true"]');
  expect(activeBlock).not.toBeNull();
  expect(activeBlock?.className).toContain("bg-slate-100");

  const wrongEls = container.querySelectorAll('[data-word-wrong="true"]');
  expect(Array.from(wrongEls).map((el) => el.textContent)).toEqual([
    "word1",
    "word2",
  ]);
  for (const el of wrongEls) {
    expect(el.className).toContain("bg-red-100");
    expect(el.className).toContain("text-red-700");
  }

  const deferredWord = screen.getByText("word10");
  expect(deferredWord.getAttribute("data-word-wrong")).toBeNull();
  expect(deferredWord.className).not.toContain("red");
  expect(container.innerHTML).not.toMatch(/green|emerald|lime|teal/);
});

test("test_chat_thread_when_all_scored_words_correct_renders_uncoloured_words_without_green", () => {
  // Arrange
  const words = ["Good", "morning", "everyone"].map((word) => ({
    word,
    error: 0.0,
    wrong: false,
    expected: word.toLowerCase(),
    heard: word.toLowerCase(),
  }));

  // Act
  const { container } = render(
    <ChatThread
      messages={[{ role: "user", content: "🎤 Good morning everyone", words }]}
      isLoading={false}
      error={null}
    />,
  );

  // Assert
  expect(container.querySelector('[data-active-block="true"]')).toBeNull();
  expect(container.querySelector('[data-word-wrong="true"]')).toBeNull();
  expect(container.innerHTML).not.toMatch(/green|emerald|lime|teal/);
});
