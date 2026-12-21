import { act, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { useVoiceRecorder } from "./useVoiceRecorder";

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function setupMockAudio(initialSamples?: Float32Array) {
  let processorCallback: ((event: AudioProcessingEvent) => void) | null = null;
  const stopTrack = vi.fn();

  const mockStream = {
    getTracks: () => [{ stop: stopTrack }],
  } as unknown as MediaStream;

  const mockProcessor = {
    connect: vi.fn(),
    disconnect: vi.fn(),
    set onaudioprocess(cb: ((event: AudioProcessingEvent) => void) | null) {
      processorCallback = cb;
    },
    get onaudioprocess() {
      return processorCallback;
    },
  };

  class MockAudioContext {
    sampleRate = 16000;
    destination = {};
    createMediaStreamSource = vi.fn(() => ({
      connect: vi.fn(),
      disconnect: vi.fn(),
    }));
    createScriptProcessor = vi.fn(() => mockProcessor);
    close = vi.fn().mockResolvedValue(undefined);
  }

  vi.stubGlobal("AudioContext", MockAudioContext);
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue(mockStream),
    },
  });

  return {
    stopTrack,
    emitSamples(samples: Float32Array) {
      processorCallback?.({
        inputBuffer: {
          getChannelData: () => samples,
        },
      } as unknown as AudioProcessingEvent);
    },
    initialSamples,
  };
}

test("test_use_voice_recorder_when_silence_timeout_elapsed_auto_stops_and_reports_error", async () => {
  // Arrange
  vi.useFakeTimers();
  const audioMock = setupMockAudio();
  const onRecorded = vi.fn();
  const onError = vi.fn();

  const { result } = renderHook(() =>
    useVoiceRecorder({
      onRecorded,
      onError,
      silenceTimeoutMs: 30_000,
    }),
  );

  // Act
  await act(async () => {
    await result.current.startRecording();
  });
  expect(result.current.isRecording).toBe(true);

  act(() => {
    audioMock.emitSamples(new Float32Array(1024)); // silence
    vi.advanceTimersByTime(30_000);
  });

  // Assert
  expect(result.current.isRecording).toBe(false);
  expect(audioMock.stopTrack).toHaveBeenCalledTimes(1);
  expect(onRecorded).not.toHaveBeenCalled();
  expect(onError).toHaveBeenCalledWith(
    expect.objectContaining({
      message: expect.stringMatching(/no speech/i),
    }),
  );
});

test("test_use_voice_recorder_when_permission_denied_reports_actionable_tip", async () => {
  // Arrange
  const permissionError = new DOMException("Permission denied", "NotAllowedError");
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: vi.fn().mockRejectedValue(permissionError),
    },
  });
  const onRecorded = vi.fn();
  const onError = vi.fn();

  const { result } = renderHook(() =>
    useVoiceRecorder({
      onRecorded,
      onError,
    }),
  );

  // Act
  await act(async () => {
    await result.current.startRecording();
  });

  // Assert
  expect(result.current.isRecording).toBe(false);
  expect(onRecorded).not.toHaveBeenCalled();
  expect(onError).toHaveBeenCalledWith(
    expect.objectContaining({
      message: expect.stringMatching(/denied/i),
      tip: expect.stringMatching(/permission/i),
    }),
  );
});

test("test_use_voice_recorder_when_unmounted_during_permission_prompt_releases_microphone", async () => {
  // Arrange
  const audioMock = setupMockAudio();
  const onError = vi.fn();
  const { result, unmount } = renderHook(() =>
    useVoiceRecorder({ onRecorded: vi.fn(), onError }),
  );

  // Act
  await act(async () => {
    const pendingStart = result.current.startRecording();
    unmount();
    await pendingStart;
  });

  // Assert
  expect(audioMock.stopTrack).toHaveBeenCalledTimes(1);
  expect(onError).not.toHaveBeenCalled();
});

test("test_use_voice_recorder_when_audio_setup_fails_releases_microphone_and_reports_error", async () => {
  // Arrange
  const audioMock = setupMockAudio();
  const close = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal(
    "AudioContext",
    class {
      close = close;
      createMediaStreamSource() {
        throw new Error("Audio setup failed");
      }
    },
  );
  const onError = vi.fn();
  const { result } = renderHook(() =>
    useVoiceRecorder({ onRecorded: vi.fn(), onError }),
  );

  // Act
  await act(async () => {
    await result.current.startRecording();
  });

  // Assert
  expect(result.current.isRecording).toBe(false);
  expect(audioMock.stopTrack).toHaveBeenCalledTimes(1);
  expect(close).toHaveBeenCalledTimes(1);
  expect(onError).toHaveBeenCalledWith(
    expect.objectContaining({ message: "Unable to start audio recording." }),
  );
});

test("test_use_voice_recorder_when_started_twice_during_permission_prompt_requests_microphone_once", async () => {
  // Arrange
  setupMockAudio();
  const { result } = renderHook(() =>
    useVoiceRecorder({ onRecorded: vi.fn(), onError: vi.fn() }),
  );

  // Act
  await act(async () => {
    await Promise.all([
      result.current.startRecording(),
      result.current.startRecording(),
    ]);
  });

  // Assert
  expect(result.current.isRecording).toBe(true);
  expect(navigator.mediaDevices.getUserMedia).toHaveBeenCalledTimes(1);
});
