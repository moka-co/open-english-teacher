import { expect, test } from "vitest";

import speechDataUrl from "../../../tests/fixtures/speech/hello_teacher.wav?inline";
import { computeRms, encodeMonoWav, trimPcmSilence } from "./wavEncoder";

/** Decode the fixture (16-bit mono PCM) the way the Web Audio API would. */
function loadSpeech(): { samples: Float32Array; sampleRate: number } {
  const binary = atob(speechDataUrl.slice(speechDataUrl.indexOf(",") + 1));
  const view = new DataView(
    Uint8Array.from(binary, (char) => char.charCodeAt(0)).buffer,
  );
  let offset = 12;
  let sampleRate = 0;
  while (offset + 8 <= view.byteLength) {
    const id = binary.slice(offset, offset + 4);
    const size = view.getUint32(offset + 4, true);
    if (id === "fmt ") {
      sampleRate = view.getUint32(offset + 12, true);
    }
    if (id === "data") {
      const samples = new Float32Array(size / 2);
      for (let i = 0; i < samples.length; i += 1) {
        samples[i] = view.getInt16(offset + 8 + i * 2, true) / 0x8000;
      }
      return { samples, sampleRate };
    }
    offset += 8 + size + (size % 2);
  }
  throw new Error("No data chunk in the speech fixture.");
}

test("test_recorder_encoding_when_given_speech_trims_silence_and_keeps_signal", () => {
  // Arrange
  const { samples, sampleRate } = loadSpeech();

  // Act
  const trimmed = trimPcmSilence(samples, sampleRate);
  const wav = encodeMonoWav(trimmed, sampleRate);

  // Assert
  expect(sampleRate).toBe(16000);
  expect(trimmed.length).toBeGreaterThan(sampleRate * 3);
  expect(trimmed.length).toBeLessThan(samples.length);
  expect(computeRms(trimmed)).toBeGreaterThan(computeRms(samples));
  expect(wav.byteLength).toBe(44 + trimmed.length * 2);
});
