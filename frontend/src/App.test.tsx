import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "./App";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

test("test_app_shell_when_rendered_displays_heading", () => {
  // Arrange
  render(<App />);

  // Act
  const heading = screen.getByRole("heading", { name: "Open English Teacher" });

  // Assert
  expect(heading).toBeVisible();
});

test("test_chat_when_user_sends_message_displays_tutor_reply", async () => {
  // Arrange
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      reply: "Great! Let's practise travel words like 'itinerary' and 'departure'.",
      model: "google/gemini-3.8-flash",
    }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  const input = screen.getByRole("textbox");
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Act
  fireEvent.change(input, {
    target: { value: "Let's practise B2 travel pronunciation" },
  });
  fireEvent.click(sendButton);

  // Assert
  expect(
    await screen.findByText(
      "Great! Let's practise travel words like 'itinerary' and 'departure'.",
    ),
  ).toBeVisible();
  expect(
    screen.getByText("Let's practise B2 travel pronunciation"),
  ).toBeVisible();
  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledTimes(1);
  });
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/chat",
    expect.objectContaining({
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        messages: [
          {
            role: "user",
            content: "Let's practise B2 travel pronunciation",
          },
        ],
      }),
    }),
  );
  expect((input as HTMLTextAreaElement).value).toBe("");
});

test("test_chat_when_api_returns_error_displays_message_and_fix_tip", async () => {
  // Arrange
  const fetchMock = vi.fn().mockResolvedValue({
    ok: false,
    status: 502,
    json: async () => ({
      detail: {
        message: "OpenRouter API key is missing or invalid.",
        tip: "Set OPENROUTER_API_KEY in .env and restart the backend.",
      },
    }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  const input = screen.getByRole("textbox");
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Act
  fireEvent.change(input, { target: { value: "Hello tutor" } });
  fireEvent.click(sendButton);

  // Assert
  expect(
    await screen.findByText("OpenRouter API key is missing or invalid."),
  ).toBeVisible();
  expect(
    screen.getByText("Set OPENROUTER_API_KEY in .env and restart the backend."),
  ).toBeVisible();
});

test("test_sidebar_when_section_selected_switches_view", () => {
  // Arrange
  render(<App />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Review" }));

  // Assert
  expect(screen.getByRole("heading", { name: "Review" })).toBeVisible();

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Statistics" }));

  // Assert
  expect(screen.getByRole("heading", { name: "Statistics" })).toBeVisible();

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Home" }));

  // Assert
  expect(screen.getByRole("textbox")).toBeVisible();
});

test("test_home_when_start_practice_clicked_fetches_opening_tutor_prompt", async () => {
  // Arrange
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      reply:
        "Hello! Would you like to try a British English phrase to say out loud?",
      model: "google/gemini-3.8-flash",
    }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Start practice" }));

  // Assert
  expect(
    await screen.findByText(
      "Hello! Would you like to try a British English phrase to say out loud?",
    ),
  ).toBeVisible();
  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/session/start",
    expect.objectContaining({ method: "POST" }),
  );
  expect(
    screen.getByRole("button", { name: "Give me a phrase to say out loud" }),
  ).toBeVisible();
});


test("test_chat_when_tutor_returns_markdown_renders_formatted_elements", async () => {
  // Arrange
  const markdownReply = [
    "Here is your sentence:",
    "",
    '**"Although the weather was rather miserable."**',
    "",
    "* **rather:** Long ah sound.",
    "* **thoroughly:** Unstressed ending.",
  ].join("\n");

  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      reply: markdownReply,
      model: "google/gemini-3.8-flash",
    }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  const input = screen.getByRole("textbox");
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Act
  fireEvent.change(input, { target: { value: "Give me a sentence" } });
  fireEvent.click(sendButton);

  // Assert
  const sentenceText = await screen.findByText(
    '"Although the weather was rather miserable."',
  );
  expect(sentenceText.closest("strong")).not.toBeNull();
  expect(screen.queryByText(/\*\*rather:\*\*/)).toBeNull();
  expect(screen.getAllByRole("listitem")).toHaveLength(2);
});
