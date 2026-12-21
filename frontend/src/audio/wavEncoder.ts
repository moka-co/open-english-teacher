/** Compute root-mean-square amplitude of normalized PCM samples in [-1, 1]. */
export function computeRms(samples: Float32Array): number {
  const sumSquares = samples.reduce((sum, sample) => sum + sample * sample, 0);
  return Math.sqrt(sumSquares / (samples.length || 1));
}

/** Trim leading and trailing silence from PCM samples while preserving padding. */
export function trimPcmSilence(
  samples: Float32Array,
  sampleRate: number,
  threshold = 0.015,
  paddingMs = 120,
): Float32Array {
  const isActive = (sample: number) => Math.abs(sample) >= threshold;
  const firstActive = samples.findIndex(isActive);
  if (firstActive === -1) {
    return new Float32Array(0);
  }
  let lastActive = samples.length - 1;
  while (!isActive(samples[lastActive])) {
    lastActive -= 1;
  }

  const paddingSamples = Math.round((sampleRate * paddingMs) / 1000);
  const start = Math.max(0, firstActive - paddingSamples);
  const end = Math.min(samples.length, lastActive + paddingSamples + 1);
  return samples.slice(start, end);
}

function writeAscii(view: DataView, offset: number, text: string): void {
  for (let i = 0; i < text.length; i += 1) {
    view.setUint8(offset + i, text.charCodeAt(i));
  }
}

/** Encode mono Float32 PCM samples into a 16-bit PCM RIFF/WAVE ArrayBuffer. */
export function encodeMonoWav(
  samples: Float32Array,
  sampleRate: number,
): ArrayBuffer {
  const bytesPerSample = 2;
  const dataByteLength = samples.length * bytesPerSample;
  const buffer = new ArrayBuffer(44 + dataByteLength);
  const view = new DataView(buffer);

  writeAscii(view, 0, "RIFF");
  view.setUint32(4, 36 + dataByteLength, true);
  writeAscii(view, 8, "WAVE");
  writeAscii(view, 12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * bytesPerSample, true);
  view.setUint16(32, bytesPerSample, true);
  view.setUint16(34, bytesPerSample * 8, true);
  writeAscii(view, 36, "data");
  view.setUint32(40, dataByteLength, true);

  samples.forEach((sample, i) => {
    const clamped = Math.max(-1, Math.min(1, sample));
    const int16 = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    view.setInt16(44 + i * bytesPerSample, Math.round(int16), true);
  });
  return buffer;
}

/** Convert an ArrayBuffer into a standard base64 string. */
export function arrayBufferToBase64(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode(...bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}
