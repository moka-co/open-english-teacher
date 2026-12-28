import { act, cleanup, fireEvent, render, renderHook, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { VoiceRecordButton } from "../components/VoiceRecordButton";
import { useRecordingShortcut } from "./useRecordingShortcut";
import { useVoiceRecorder } from "./useVoiceRecorder";

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

function stubMicrophone() {
  const processor = {
    connect: vi.fn(),
    disconnect: vi.fn(),
    onaudioprocess: null as ((event: AudioProcessingEvent) => void) | null,
  };
  const stopTrack = vi.fn();
  vi.stubGlobal(
    "AudioContext",
    class {
      sampleRate = 16000;
      destination = {};
      createMediaStreamSource = () => ({ connect: vi.fn(), disconnect: vi.fn() });
      createScriptProcessor = () => processor;
      close = vi.fn().mockResolvedValue(undefined);
    },
  );
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue({ getTracks: () => [{ stop: stopTrack }] }),
    },
  });
  const speak = () =>
    processor.onaudioprocess?.({
      inputBuffer: { getChannelData: () => new Float32Array(256).fill(0.3) },
    } as unknown as AudioProcessingEvent);
  return { speak, stopTrack };
}

test("test_use_voice_recorder_when_cancelled_discards_audio_and_releases_microphone", async () => {
  // Arrange
  const { speak, stopTrack } = stubMicrophone();
  const onRecorded = vi.fn();
  const onError = vi.fn();
  const { result } = renderHook(() => useVoiceRecorder({ onRecorded, onError }));
  await act(async () => {
    await result.current.startRecording();
  });
  act(speak);
  expect(result.current.getLevel()).toBeCloseTo(0.3);

  // Act
  act(() => result.current.cancelRecording());

  // Assert
  expect(result.current.isRecording).toBe(false);
  expect(result.current.getLevel()).toBe(0);
  expect(stopTrack).toHaveBeenCalledTimes(1);
  expect(onRecorded).not.toHaveBeenCalled();
  expect(onError).not.toHaveBeenCalled();
});

test("test_voice_record_button_when_recording_shows_timer_level_and_cancel", () => {
  // Arrange
  vi.useFakeTimers();
  const onCancel = vi.fn();
  render(
    <VoiceRecordButton isRecording onToggle={vi.fn()} onCancel={onCancel} getLevel={() => 0.05} />,
  );

  // Act
  act(() => {
    vi.advanceTimersByTime(65_000);
  });
  fireEvent.click(screen.getByRole("button", { name: "Cancel recording" }));

  // Assert
  expect(screen.getByText("1:05")).toBeVisible();
  expect(screen.getByTestId("recording-level").style.width).not.toBe("0%");
  expect(onCancel).toHaveBeenCalledTimes(1);
});

test("test_recording_shortcut_when_keys_pressed_toggles_and_cancels", () => {
  // Arrange
  const toggle = vi.fn();
  const cancel = vi.fn();
  const { rerender } = renderHook(
    ({ isRecording }) => useRecordingShortcut({ enabled: true, isRecording, toggle, cancel }),
    { initialProps: { isRecording: false } },
  );

  // Act
  fireEvent.keyDown(window, { key: "Escape" });
  fireEvent.keyDown(window, { code: "KeyR", altKey: true, ctrlKey: true });
  fireEvent.keyDown(window, { code: "KeyR", altKey: true });
  rerender({ isRecording: true });
  fireEvent.keyDown(window, { key: "Escape" });

  // Assert
  expect(toggle).toHaveBeenCalledTimes(1);
  expect(cancel).toHaveBeenCalledTimes(1);
});

test("test_recording_shortcut_when_disabled_does_not_start_recording", () => {
  // Arrange
  const toggle = vi.fn();
  renderHook(() =>
    useRecordingShortcut({ enabled: false, isRecording: false, toggle, cancel: vi.fn() }),
  );

  // Act
  fireEvent.keyDown(window, { code: "KeyR", altKey: true });

  // Assert
  expect(toggle).not.toHaveBeenCalled();
});
