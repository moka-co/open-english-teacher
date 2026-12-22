import type { WordScore } from "../api/chat";

export interface ActiveCorrectionBlock {
  startIndex: number;
  endIndex: number;
  wrongIndices: number[];
}

function splitThirds(wrongIndices: number[], wordCount: number): number[][] {
  if (wrongIndices.length <= 1 || wordCount <= 6) {
    return [wrongIndices];
  }
  const first: number[] = [];
  const middle: number[] = [];
  const last: number[] = [];
  for (const index of wrongIndices) {
    const third = Math.floor((index * 3) / wordCount);
    if (third === 0) {
      first.push(index);
    } else if (third === 1) {
      middle.push(index);
    } else {
      last.push(index);
    }
  }
  if (first.length === 0 || last.length === 0) {
    return [wrongIndices];
  }
  const firstAnchor = first[first.length - 1];
  const lastAnchor = last[0];
  const left = [...first];
  const rightMiddle: number[] = [];
  for (const index of middle) {
    if (index - firstAnchor <= lastAnchor - index) {
      left.push(index);
    } else {
      rightMiddle.push(index);
    }
  }
  return [left, [...rightMiddle, ...last]];
}

export function getActiveCorrectionBlock(
  words: WordScore[],
  contextWords = 2,
): ActiveCorrectionBlock | null {
  const wrongIndices = words
    .map((item, index) => (item.wrong ? index : -1))
    .filter((index) => index >= 0);
  if (wrongIndices.length === 0) {
    return null;
  }

  const chunks: number[][] = [];
  for (const group of splitThirds(wrongIndices, words.length)) {
    for (let offset = 0; offset < group.length; offset += 3) {
      chunks.push(group.slice(offset, offset + 3));
    }
  }

  const activeWrong = chunks[0];
  const startIndex = Math.max(0, activeWrong[0] - contextWords);
  let endIndex = Math.min(words.length - 1, activeWrong[activeWrong.length - 1] + contextWords);
  if (chunks.length > 1) {
    const boundary = Math.floor((activeWrong[activeWrong.length - 1] + chunks[1][0]) / 2);
    endIndex = Math.min(endIndex, boundary);
  }
  endIndex = Math.max(endIndex, activeWrong[activeWrong.length - 1]);

  return {
    startIndex,
    endIndex,
    wrongIndices: activeWrong,
  };
}
