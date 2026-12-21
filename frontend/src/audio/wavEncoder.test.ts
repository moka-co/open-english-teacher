import { expect, test } from "vitest";

import {
  arrayBufferToBase64,
  computeRms,
  encodeMonoWav,
  trimPcmSilence,
} from "./wavEncoder";

test("test_compute_rms_when_samples_nonzero_returns_expected_root_mean_square", () => {
  // Arrange
  const samples = new Float32Array([0.5, -0.5, 0.5, -0.5]);

  // Act
  const rms = computeRms(samples);

  // Assert
  expect(rms).toBeCloseTo(0.5, 5);
});

test("test_trim_pcm_silence_when_leading_and_trailing_silence_trims_with_padding", () => {
  // Arrange
  const sampleRate = 1000; // 1 sample = 1 ms
  const samples = new Float32Array(200);
  samples[80] = 0.4;
  samples[81] = -0.5;
  samples[82] = 0.3;

  // Act
  const trimmed = trimPcmSilence(samples, sampleRate, 0.02, 10);

  // Assert
  // 10ms padding before index 80 (70) through 10ms padding after index 82 (92) -> 23 samples
  expect(trimmed.length).toBe(23);
  expect(trimmed[10]).toBeCloseTo(0.4, 5);
  expect(trimmed[11]).toBeCloseTo(-0.5, 5);
  expect(trimmed[12]).toBeCloseTo(0.3, 5);
});

test("test_trim_pcm_silence_when_all_samples_silent_returns_empty_array", () => {
  // Arrange
  const silent = new Float32Array([0.001, -0.002, 0, 0.003]);

  // Act
  const trimmed = trimPcmSilence(silent, 16000, 0.02, 100);

  // Assert
  expect(trimmed.length).toBe(0);
});

test("test_encode_mono_wav_when_samples_given_produces_valid_riff_wave_header_and_pcm_data", () => {
  // Arrange
  const samples = new Float32Array([0, 0.5, -0.5]);
  const sampleRate = 16000;

  // Act
  const buffer = encodeMonoWav(samples, sampleRate);
  const view = new DataView(buffer);

  // Assert
  expect(buffer.byteLength).toBe(44 + samples.length * 2);
  expect(String.fromCharCode(view.getUint8(0), view.getUint8(1), view.getUint8(2), view.getUint8(3))).toBe("RIFF");
  expect(String.fromCharCode(view.getUint8(8), view.getUint8(9), view.getUint8(10), view.getUint8(11))).toBe("WAVE");
  expect(view.getUint16(22, true)).toBe(1); // mono
  expect(view.getUint32(24, true)).toBe(16000);
  expect(view.getUint16(34, true)).toBe(16); // 16-bit
  expect(view.getInt16(44, true)).toBe(0);
  expect(view.getInt16(46, true)).toBeGreaterThan(16000);
  expect(view.getInt16(48, true)).toBeLessThan(-16000);
});

test("test_array_buffer_to_base64_when_bytes_given_encodes_correctly", () => {
  // Arrange
  const bytes = new Uint8Array([72, 101, 108, 108, 111]).buffer; // "Hello"

  // Act
  const encoded = arrayBufferToBase64(bytes);

  // Assert
  expect(encoded).toBe("SGVsbG8=");
});
