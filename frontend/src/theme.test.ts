import { expect, test } from "vitest";

import css from "./index.css?raw";

function readColour(name: string): string {
  return css.match(new RegExp(`--color-${name}:\\s*(#[0-9a-f]{6});`, "i"))?.[1].toLowerCase() ?? "";
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((start) => {
    const channel = parseInt(hex.slice(start, start + 2), 16) / 255;
    return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(first: string, second: string): number {
  const [dark, light] = [luminance(first), luminance(second)].sort((a, b) => a - b);
  return (light + 0.05) / (dark + 0.05);
}

test("test_theme_when_loaded_uses_softened_blue_and_union_jack_red", () => {
  // Arrange
  const palette = { blue: "#456399", red: "#c8102e" };

  // Act
  const theme = { blue: readColour("blue-600"), red: readColour("red-600") };

  // Assert
  expect(theme).toEqual(palette);
});

test.each([
  ["blue-600", "white"],
  ["blue-700", "blue-50"],
  ["blue-700", "blue-100"],
  ["red-600", "white"],
  ["red-500", "red-50"],
  ["red-700", "red-100"],
  ["red-700", "red-200"],
  ["red-800", "red-50"],
  ["slate-500", "slate-50"],
  ["slate-500", "slate-100"],
])("test_theme_when_%s_is_paired_with_%s_meets_text_contrast", (first, second) => {
  // Arrange
  const hexOf = (name: string) => (name === "white" ? "#ffffff" : readColour(name));

  // Act
  const ratio = contrast(hexOf(first), hexOf(second));

  // Assert
  expect(ratio).toBeGreaterThanOrEqual(4.5);
});
