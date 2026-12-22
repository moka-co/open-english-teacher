import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { OnboardingScreen } from "./OnboardingScreen";
import { PinUnlockScreen } from "./PinUnlockScreen";

describe("OnboardingScreen", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("test_onboarding_screen_when_valid_setup_submitted_calls_on_complete", async () => {
    // Arrange
    const onComplete = vi.fn();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          registered: true,
          unlocked: true,
          native_language: "italian",
          keep_data: false,
          reset_pin_configured: false,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    render(<OnboardingScreen onComplete={onComplete} />);

    // Act
    fireEvent.change(screen.getByLabelText("Create PIN"), { target: { value: "1234" } });
    fireEvent.change(screen.getByLabelText("Confirm PIN"), { target: { value: "1234" } });
    fireEvent.change(screen.getByLabelText("Keep my data"), { target: { value: "no" } });
    fireEvent.click(screen.getByRole("button", { name: "Start learning" }));

    // Assert
    await waitFor(() => expect(onComplete).toHaveBeenCalledTimes(1));
  });
});

describe("PinUnlockScreen", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("test_pin_unlock_screen_when_wrong_pin_entered_shows_error", async () => {
    // Arrange
    const onUnlock = vi.fn();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({ detail: { message: "Incorrect PIN.", tip: "Try again." } }),
        { status: 401, headers: { "Content-Type": "application/json" } },
      ),
    );
    render(<PinUnlockScreen onUnlock={onUnlock} />);

    // Act
    fireEvent.change(screen.getByLabelText("PIN"), { target: { value: "0000" } });
    fireEvent.click(screen.getByRole("button", { name: "Unlock" }));

    // Assert
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Incorrect PIN."));
    expect(onUnlock).not.toHaveBeenCalled();
  });

  it("test_pin_unlock_screen_when_forgot_pin_reset_submitted_calls_on_unlock", async () => {
    // Arrange
    const onUnlock = vi.fn();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          registered: true,
          unlocked: true,
          native_language: "italian",
          keep_data: true,
          reset_pin_configured: true,
          pin_reset: true,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } },
      ),
    );
    render(<PinUnlockScreen onUnlock={onUnlock} resetPinConfigured />);

    // Act
    fireEvent.click(screen.getByRole("button", { name: "Forgot PIN?" }));
    fireEvent.change(screen.getByLabelText("RESET_PIN from .env"), {
      target: { value: "9999" },
    });
    fireEvent.change(screen.getByLabelText("New PIN"), { target: { value: "5678" } });
    fireEvent.click(screen.getByRole("button", { name: "Reset PIN & Unlock" }));

    // Assert
    await waitFor(() => expect(onUnlock).toHaveBeenCalledTimes(1));
  });
});
