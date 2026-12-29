import type { ChatMessage, WordScore } from "../api/chat";

const normalize = (text: string): string[] =>
  text
    .toLowerCase()
    .replace(/’/g, "'")
    .match(/[\p{L}\p{N}]+(?:'[\p{L}\p{N}]+)*/gu) ?? [];

/** Whether `text` contains exactly the words that were read, in the same order. */
export function containsReading(text: string, words: WordScore[]): boolean {
  const spoken = normalize(words.map((item) => item.word).join(" "));
  return spoken.length > 2 && ` ${normalize(text).join(" ")} `.includes(` ${spoken.join(" ")} `);
}

/** Same rule as the server: at least half of the spoken words belong to the sentence. */
export function isAttemptAt(sentence: string, words: WordScore[]): boolean {
  const expected = new Set(normalize(sentence));
  const known = words.filter((item) => normalize(item.word).every((part) => expected.has(part)));
  return words.length > 0 && known.length * 2 >= words.length;
}

/** Position of the last recording, when it is a scored reading of `sentence`. */
export function findLastAttempt(messages: ChatMessage[], sentence: string): number | null {
  for (let index = messages.length - 1; index >= 0; index -= 1) {
    const { audio_path, audio_url, words } = messages[index];
    if (audio_path || audio_url) {
      return words && isAttemptAt(sentence, words) ? index : null;
    }
  }
  return null;
}

/** Splits "front-row" into its spoken words and what stands between them. */
export function splitCompound(token: string): { text: string; partIndex: number | null }[] {
  let count = 0;
  return token
    .split(/([-–—/]+)/)
    .filter(Boolean)
    .map((text) => ({ text, partIndex: normalize(text).length > 0 ? count++ : null }));
}

/**
 * For each spoken word written in the sentence ("token-part", so that both words of
 * "front-row" have their own place), the position of the wrong word it stands for.
 * Words the student skipped or added are passed over.
 */
export function locateWrongWords(
  sentence: string,
  words: WordScore[],
  wrongIndices: number[],
): Map<string, number> {
  const located = new Map<string, number>();
  let next = 0;
  sentence.trim().split(/\s+/).forEach((token, tokenIndex) => {
    normalize(token).forEach((part, partIndex) => {
      const found = words.findIndex(
        (item, index) => index >= next && normalize(item.word).join(" ") === part,
      );
      if (found >= 0) {
        next = found + 1;
        if (wrongIndices.includes(found)) {
          located.set(`${tokenIndex}-${partIndex}`, found);
        }
      }
    });
  });
  return located;
}
