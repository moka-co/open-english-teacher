import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { VoiceRecordButton } from "./VoiceRecordButton";

afterEach(() => {
  cleanup();
});

test("test_voice_record_button_when_idle_renders_record_audio_button", () => {
  // Arrange
  render(<VoiceRecordButton isRecording={false} onToggle={vi.fn()} />);

  // Act
  const button = screen.getByRole("button", { name: "Record audio" });

  // Assert
  expect(button).toBeVisible();
  expect(screen.queryByText("Recording...")).toBeNull();
});

test("test_voice_record_button_when_recording_renders_stop_state_and_recording_label", () => {
  // Arrange
  render(<VoiceRecordButton isRecording={true} onToggle={vi.fn()} />);

  // Act
  const button = screen.getByRole("button", { name: "Stop recording" });

  // Assert
  expect(button).toBeVisible();
  expect(screen.getByText("Recording...")).toBeVisible();
});

test("test_voice_record_button_when_clicked_invokes_on_toggle", () => {
  // Arrange
  const onToggle = vi.fn();
  render(<VoiceRecordButton isRecording={false} onToggle={onToggle} />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));

  // Assert
  expect(onToggle).toHaveBeenCalledTimes(1);
});

test("test_voice_record_button_when_disabled_is_not_clickable", () => {
  // Arrange
  const onToggle = vi.fn();
  render(
    <VoiceRecordButton isRecording={false} disabled={true} onToggle={onToggle} />,
  );

  // Act
  const button = screen.getByRole("button", { name: "Record audio" });
  fireEvent.click(button);

  // Assert
  expect(button).toBeDisabled();
  expect(onToggle).not.toHaveBeenCalled();
});
