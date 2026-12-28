import { expect, test } from "vitest";

import { formatWhen } from "./dates";

const NOW = new Date(2026, 11, 28, 15, 0);
const at = (day: number, hour: number) => new Date(2026, 11, day, hour, 5).toISOString();

test("test_format_when_when_later_today_says_today", () => {
  // Arrange
  const date = at(28, 18);

  // Act
  const text = formatWhen(date, NOW);

  // Assert
  expect(text).toBe("today at 18:05");
});

test("test_format_when_when_next_day_says_tomorrow", () => {
  // Arrange
  const date = at(29, 9);

  // Act
  const text = formatWhen(date, NOW);

  // Assert
  expect(text).toBe("tomorrow at 09:05");
});

test("test_format_when_when_further_away_names_the_day", () => {
  // Arrange
  const date = at(31, 9);

  // Act
  const text = formatWhen(date, NOW);

  // Assert
  expect(text).toBe("Thursday 31 December at 09:05");
});

test("test_format_when_when_date_is_invalid_returns_empty_text", () => {
  // Arrange
  const date = "not a date";

  // Act
  const text = formatWhen(date, NOW);

  // Assert
  expect(text).toBe("");
});
