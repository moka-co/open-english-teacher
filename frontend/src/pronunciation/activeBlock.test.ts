import { describe, expect, it } from "vitest";
import type { WordScore } from "../api/chat";
import { getActiveCorrectionBlock } from "./activeBlock";

function makeWords(count: number, wrongIndices: number[]): WordScore[] {
  const wrongSet = new Set(wrongIndices);
  return Array.from({ length: count }, (_, index) => ({
    word: `w${index}`,
    error: wrongSet.has(index) ? 0.8 : 0.0,
    wrong: wrongSet.has(index),
    expected: `e${index}`,
    heard: wrongSet.has(index) ? `h${index}` : `e${index}`,
  }));
}

describe("getActiveCorrectionBlock", () => {
  it("test_get_active_correction_block_when_no_words_wrong_returns_null", () => {
    // Arrange
    const words = makeWords(6, []);

    // Act
    const result = getActiveCorrectionBlock(words);

    // Assert
    expect(result).toBeNull();
  });

  it("test_get_active_correction_block_when_short_sentence_has_distant_errors_keeps_one_block", () => {
    // Arrange
    const words = makeWords(6, [0, 5]);

    // Act
    const result = getActiveCorrectionBlock(words);

    // Assert
    expect(result).not.toBeNull();
    expect(result?.wrongIndices).toEqual([0, 5]);
    expect(result?.startIndex).toBe(0);
    expect(result?.endIndex).toBe(5);
  });

  it("test_get_active_correction_block_when_long_sentence_has_five_errors_caps_first_block_at_three", () => {
    // Arrange
    const words = makeWords(12, [1, 2, 3, 4, 10]);

    // Act
    const result = getActiveCorrectionBlock(words);

    // Assert
    expect(result).not.toBeNull();
    expect(result?.wrongIndices).toEqual([1, 2, 3]);
    expect(result?.endIndex).toBeLessThan(10);
  });

  it("test_get_active_correction_block_when_two_middle_third_errors_present_uses_original_first_third_anchor", () => {
    // Arrange
    const words = makeWords(15, [1, 6, 8, 13]);

    // Act
    const result = getActiveCorrectionBlock(words);

    // Assert
    expect(result).not.toBeNull();
    expect(result?.wrongIndices).toEqual([1, 6]);
  });
});
