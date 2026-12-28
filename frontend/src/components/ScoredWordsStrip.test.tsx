import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { ScoredWordsStrip } from "./ScoredWordsStrip";

afterEach(cleanup);

test("test_word_details_when_small_word_is_wrong_offers_it_with_the_next_word", () => {
  // Arrange
  render(
    <ScoredWordsStrip
      words={[
        { word: "a", error: 1, wrong: true, expected: "ə", heard: "ɛ", example: "a ship" },
        { word: "ship", error: 0, wrong: false, expected: "ʃ ɪ p", heard: "ʃ ɪ p" },
      ]}
    />,
  );

  // Act
  fireEvent.click(screen.getByRole("button", { name: "a" }));

  // Assert
  expect(screen.getByText("/ə/")).toBeVisible();
  expect(screen.getByRole("button", { name: "Pronounce phrase: a ship" })).toBeVisible();
});
