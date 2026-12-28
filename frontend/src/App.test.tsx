import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  });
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

test("test_home_when_empty_offers_start_buttons_and_direct_chat", () => {
  // Arrange
  render(<App />);

  // Act
  const textbox = screen.getByRole("textbox", { name: "Message" });
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Assert
  expect(textbox).toBeVisible();
  expect(sendButton).toBeVisible();
  expect(screen.getByRole("button", { name: "Start practising" })).toBeVisible();
  expect(screen.queryByRole("button", { name: /^Review \d/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Just chat" }));
  expect(textbox).toHaveFocus();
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


test("test_app_when_sidebar_clicked_logs_user_action_event", async () => {
  // Arrange
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 201,
    json: async () => ({ logged: true, timestamp: "2026-12-21T10:00:00Z" }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Review" }));

  // Assert
  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/events/action",
      expect.objectContaining({
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          action: "sidebar_section_selected",
          session_id: null,
          metadata: { section: "review" },
        }),
      }),
    );
  });
});


test("test_app_when_mounted_resumes_previous_conversation", async () => {
  // Arrange
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      session: {
        id: 3,
        title: "Travel practice",
        started_at: "2026-12-21T10:00:00Z",
        ended_at: null,
        minutes_active: null,
        message_count: 2,
      },
      messages: [
        { role: "user", content: "Travel practice" },
        { role: "assistant", content: "Welcome back to your travel session!" },
      ],
      sessions: [
        {
          id: 3,
          title: "Travel practice",
          started_at: "2026-12-21T10:00:00Z",
          ended_at: null,
          minutes_active: null,
          message_count: 2,
        },
      ],
    }),
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  render(<App />);

  // Assert
  expect(
    await screen.findByText("Welcome back to your travel session!"),
  ).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Travel practice" }),
  ).toBeVisible();
});

test("test_chat_when_clear_command_submitted_starts_fresh_session", async () => {
  // Arrange
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/sessions/current") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 1,
            title: "Old chat",
            started_at: "2026-12-21T10:00:00Z",
            ended_at: null,
            minutes_active: null,
            message_count: 1,
          },
          messages: [{ role: "user", content: "Old chat" }],
          sessions: [
            {
              id: 1,
              title: "Old chat",
              started_at: "2026-12-21T10:00:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 1,
            },
          ],
        }),
      };
    }
    if (url === "/api/sessions/clear") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 2,
            title: "New conversation",
            started_at: "2026-12-21T10:05:00Z",
            ended_at: null,
            minutes_active: null,
            message_count: 0,
          },
          messages: [],
          sessions: [
            {
              id: 2,
              title: "New conversation",
              started_at: "2026-12-21T10:05:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 0,
            },
            {
              id: 1,
              title: "Old chat",
              started_at: "2026-12-21T10:00:00Z",
              ended_at: "2026-12-21T10:05:00Z",
              minutes_active: 1.0,
              message_count: 1,
            },
          ],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  await screen.findByRole("button", { name: "Old chat" });

  const input = screen.getByRole("textbox", { name: "Message" });
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Act
  fireEvent.change(input, { target: { value: "/clear" } });
  fireEvent.click(sendButton);

  // Assert
  expect(
    await screen.findByText("Chat with your English tutor to start practising."),
  ).toBeVisible();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/sessions/clear",
    expect.objectContaining({ method: "POST" }),
  );
  expect(fetchMock).not.toHaveBeenCalledWith("/api/chat", expect.anything());
});

test("test_sidebar_when_previous_session_clicked_loads_its_messages", async () => {
  // Arrange
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/sessions/current") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 2,
            title: "New conversation",
            started_at: "2026-12-21T10:05:00Z",
            ended_at: null,
            minutes_active: null,
            message_count: 0,
          },
          messages: [],
          sessions: [
            {
              id: 2,
              title: "New conversation",
              started_at: "2026-12-21T10:05:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 0,
            },
            {
              id: 1,
              title: "Earlier session",
              started_at: "2026-12-21T09:00:00Z",
              ended_at: "2026-12-21T09:10:00Z",
              minutes_active: 5.0,
              message_count: 2,
            },
          ],
        }),
      };
    }
    if (url === "/api/sessions/1/activate") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 1,
            title: "Earlier session",
            started_at: "2026-12-21T09:00:00Z",
            ended_at: null,
            minutes_active: 5.0,
            message_count: 2,
          },
          messages: [
            { role: "user", content: "Earlier session" },
            { role: "assistant", content: "Restored earlier reply." },
          ],
          sessions: [
            {
              id: 2,
              title: "New conversation",
              started_at: "2026-12-21T10:05:00Z",
              ended_at: "2026-12-21T10:06:00Z",
              minutes_active: 0.0,
              message_count: 0,
            },
            {
              id: 1,
              title: "Earlier session",
              started_at: "2026-12-21T09:00:00Z",
              ended_at: null,
              minutes_active: 5.0,
              message_count: 2,
            },
          ],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  const historyButton = await screen.findByRole("button", {
    name: "Earlier session",
  });

  // Act
  fireEvent.click(historyButton);

  // Assert
  expect(await screen.findByText("Restored earlier reply.")).toBeVisible();
});

test("test_settings_when_delete_all_chats_confirmed_clears_history", async () => {
  // Arrange
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url === "/api/sessions/current") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 1,
            title: "First chat",
            started_at: "2026-12-21T10:00:00Z",
            ended_at: null,
            minutes_active: null,
            message_count: 1,
          },
          messages: [{ role: "user", content: "First chat" }],
          sessions: [
            {
              id: 1,
              title: "First chat",
              started_at: "2026-12-21T10:00:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 1,
            },
          ],
        }),
      };
    }
    if (url === "/api/sessions" && init?.method === "DELETE") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          session: {
            id: 2,
            title: "New conversation",
            started_at: "2026-12-21T10:10:00Z",
            ended_at: null,
            minutes_active: null,
            message_count: 0,
          },
          messages: [],
          sessions: [
            {
              id: 2,
              title: "New conversation",
              started_at: "2026-12-21T10:10:00Z",
              ended_at: null,
              minutes_active: null,
              message_count: 0,
            },
          ],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);
  await screen.findByRole("button", { name: "First chat" });

  // Act
  expect(screen.queryByRole("button", { name: "Delete all chats" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Settings" }));
  expect(screen.getByRole("heading", { name: "My Data" })).toBeVisible();
  expect(
    within(screen.getByRole("navigation", { name: "Primary" })).queryByText("Settings"),
  ).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Delete all chats" }));
  expect(screen.getByText(/topic progress and reviews/)).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalledWith("/api/sessions", expect.anything());
  fireEvent.click(screen.getByRole("button", { name: "Confirm delete all chats" }));
  expect(await screen.findByText("All chats deleted.")).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Home" }));

  // Assert
  expect(
    await screen.findByText("Chat with your English tutor to start practising."),
  ).toBeVisible();
  expect(screen.queryByRole("button", { name: "First chat" })).toBeNull();
});

/** Fake microphone. The returned function feeds one frame of speech to the recorder. */
function stubMicrophone() {
  const processorState: {
    onProcess: ((event: AudioProcessingEvent) => void) | null;
  } = { onProcess: null };
  const mockStream = {
    getTracks: () => [{ stop: vi.fn() }],
  } as unknown as MediaStream;
  const mockProcessor = {
    connect: vi.fn(),
    disconnect: vi.fn(),
    set onaudioprocess(cb: ((event: AudioProcessingEvent) => void) | null) {
      processorState.onProcess = cb;
    },
    get onaudioprocess() {
      return processorState.onProcess;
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

  return () => {
    const speechChunk = new Float32Array(256);
    speechChunk[10] = 0.4;
    speechChunk[11] = -0.35;
    processorState.onProcess?.({
      inputBuffer: { getChannelData: () => speechChunk },
    } as unknown as AudioProcessingEvent);
  };
}

test("test_voice_chat_when_mic_toggled_twice_sends_wav_and_displays_tutor_reply", async () => {
  // Arrange
  const speak = stubMicrophone();

  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    status: 200,
    json: async () => ({
      reply: "Clear pronunciation!",
      transcript: "Hello tutor",
      audio_path: "audio/20261221T170000Z_12345678.wav",
      model: "google/gemini-3.8-flash",
    }),
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<App />);

  // Act - 1st click starts recording
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
  const stopButton = await screen.findByRole("button", {
    name: "Stop recording",
  });
  expect(screen.getByText("Recording...")).toBeVisible();

  speak();

  // Act - 2nd click stops recording and sends audio
  fireEvent.click(stopButton);

  // Assert
  expect(await screen.findByText("🎤 Hello tutor")).toBeVisible();
  expect(await screen.findByText(/Clear pronunciation!/)).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Replay recording" }),
  ).toBeVisible();
  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/voice/chat",
      expect.objectContaining({
        method: "POST",
        headers: { "Content-Type": "application/json" },
      }),
    );
  });
});

test("shows the transcript while the tutor is still thinking", async () => {
  // Arrange
  const speak = stubMicrophone();
  const fetchMock = vi.fn().mockImplementation((url: string) => {
    if (url === "/api/voice/chat") {
      return new Promise(() => {});
    }
    return Promise.resolve({
      ok: true,
      json: async () => (url === "/api/voice/transcribe" ? { transcript: "Hello tutor" } : {}),
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
  const stopButton = await screen.findByRole("button", { name: "Stop recording" });
  speak();
  fireEvent.click(stopButton);

  // Assert
  expect(await screen.findByText("🎤 Hello tutor")).toBeVisible();
});

test("test_app_when_chat_or_voice_response_contains_examples_displays_playable_examples", async () => {
  // Arrange
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/chat") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          reply: "Try saying this sentence aloud.",
          model: "google/gemini-3.8-flash",
          examples: ["thought", "Could you check, please?"],
        }),
      };
    }
    return { ok: true, status: 200, json: async () => ({}) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  const input = screen.getByRole("textbox", { name: "Message" });
  const sendButton = screen.getByRole("button", { name: "Send" });

  // Act
  fireEvent.change(input, { target: { value: "Give me a sentence" } });
  fireEvent.click(sendButton);

  // Assert
  expect(await screen.findByText("Try saying this sentence aloud.")).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Pronounce thought" }),
  ).toBeVisible();
  expect(
    screen.getByRole("button", {
      name: "Pronounce phrase: Could you check, please?",
    }),
  ).toBeVisible();
  expect(
    screen.getByRole("button", { name: "Pronounce word: check" }),
  ).toBeVisible();
});


test("test_practice_screen_when_topic_and_difficulty_selected_sends_preferences_with_chat", async () => {
  // Arrange
  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url === "/api/practice/options") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          themes: ["travel and holidays", "sport"],
          difficulties: ["easy", "medium", "hard"],
        }),
      } as Response;
    }
    if (url === "/api/chat") {
      return {
        ok: true,
        status: 200,
        json: async () => ({ reply: "Try this sport sentence.", model: "fake", session_id: null }),
      } as Response;
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({}),
    } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  // Act
  fireEvent.change(await screen.findByLabelText("Topic"), {
    target: { value: "sport" },
  });
  fireEvent.change(screen.getByLabelText("Difficulty"), {
    target: { value: "hard" },
  });
  fireEvent.change(screen.getByLabelText("Message"), {
    target: { value: "Give me a sentence" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));

  // Assert
  await waitFor(() => {
    const chatCall = fetchMock.mock.calls.find(([url]) => String(url) === "/api/chat");
    expect(chatCall).toBeDefined();
    const body = JSON.parse(
      String((chatCall as unknown as [RequestInfo | URL, RequestInit?])[1]?.body),
    );
    expect(body.topic).toBe("sport");
    expect(body.difficulty).toBe("hard");
  });
});


test("test_voice_chat_when_response_includes_wrong_words_renders_soft_red_highlighting", async () => {
  // Arrange
  const stopRecording = vi.fn();
  const startRecording = vi.fn();
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: vi.fn().mockResolvedValue({
        getTracks: () => [{ stop: stopRecording }],
      }),
    },
  });
  class FakeAudioContext {
    sampleRate = 16000;
    createMediaStreamSource() {
      return { connect: vi.fn(), disconnect: vi.fn() };
    }
    createScriptProcessor() {
      const processor = {
        connect: () => {
          queueMicrotask(() => {
            processor.onaudioprocess?.({
              inputBuffer: {
                getChannelData: () => new Float32Array([0.1, -0.1, 0.2, -0.2]),
              },
            });
          });
        },
        disconnect: vi.fn(),
        onaudioprocess: null as ((event: unknown) => void) | null,
      };
      return processor;
    }
    close = vi.fn();
    destination = {};
  }
  vi.stubGlobal("AudioContext", FakeAudioContext);
  startRecording.mockReturnValue(undefined);

  const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    if (url === "/api/voice/chat") {
      return {
        ok: true,
        status: 200,
        json: async () => ({
          reply: "Watch the vowel in ship.",
          transcript: "Ship is big",
          audio_path: "data/audio/1.wav",
          model: "fake",
          pronunciation_status: "checked",
          words: [
            { word: "Ship", error: 0.8, wrong: true, expected: "ʃɪp", heard: "ʃiːp" },
            { word: "is", error: 0.0, wrong: false, expected: "ɪz", heard: "ɪz" },
            { word: "big", error: 0.0, wrong: false, expected: "bɪɡ", heard: "bɪɡ" },
          ],
        }),
      } as Response;
    }
    return {
      ok: true,
      status: 200,
      json: async () => ({}),
    } as Response;
  });
  vi.stubGlobal("fetch", fetchMock);
  const { container } = render(<App />);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
  await waitFor(() => {
    expect(screen.getByRole("button", { name: "Stop recording" })).toBeVisible();
  });
  fireEvent.click(screen.getByRole("button", { name: "Stop recording" }));

  // Assert
  await waitFor(() => {
    const wrongEl = container.querySelector('[data-word-wrong="true"]');
    expect(wrongEl).not.toBeNull();
    expect(wrongEl?.textContent).toBe("Ship");
    expect(wrongEl?.className).toContain("bg-red-100");
    expect(wrongEl?.className).toContain("text-red-700");
  });
  const bigEl = screen.getByText("big");
  expect(bigEl.getAttribute("data-word-wrong")).toBeNull();
  expect(bigEl.className).not.toContain("red");
});

test("test_home_when_last_session_exists_displays_three_stat_last_session_summary", async () => {
  // Arrange
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.includes("/api/sessions/current")) {
        return new Response(
          JSON.stringify({ session_id: 2, title: "1 Jan, 10:30", messages: [] }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      if (url.includes("/api/statistics")) {
        return new Response(
          JSON.stringify({
            last_session: {
              session_id: 1,
              title: "1 Jan, 10:00",
              started_at: "2026-01-01T10:00:00Z",
              ended_at: "2026-01-01T10:15:00Z",
              is_active: false,
              new_words_learned: 4,
              words_corrected: 2,
              minutes_active: 9.5,
            },
            current_session: {
              session_id: 2,
              title: "1 Jan, 10:30",
              started_at: "2026-01-01T10:30:00Z",
              ended_at: null,
              is_active: true,
              new_words_learned: 0,
              words_corrected: 0,
              minutes_active: 0,
            },
            totals: {
              total_sessions: 2,
              new_words_learned: 4,
              words_corrected: 2,
              minutes_active: 9.5,
              completed_topics: 0,
              total_topics: 1,
              missing_topics: 1,
              total_learned_sentences: 0,
              total_target_sentences: 60,
            },
            topics: [
              {
                topic: "sport",
                learned_sentences: 0,
                target_sentences: 60,
                remaining_sentences: 60,
                completed: false,
                easy_learned: 0,
                easy_target: 10,
                medium_learned: 0,
                medium_target: 20,
                hard_learned: 0,
                hard_target: 30,
              },
            ],
            missing_topics: ["sport"],
            difficult_words: [],
          }),
          { status: 200, headers: { "Content-Type": "application/json" } },
        );
      }
      return new Response(JSON.stringify({}), { status: 404 });
    }),
  );

  // Act
  render(<App />);

  // Assert
  const banner = await screen.findByLabelText("Last session summary");
  expect(banner).toBeVisible();
  expect(banner).toHaveTextContent("4");
  expect(banner).toHaveTextContent("2");
  expect(banner).toHaveTextContent("9.5 min");
  expect(
    screen.getByText("Chat with your English tutor to start practising."),
  ).toBeVisible();
});

test("test_voice_chat_when_streaming_shows_replay_immediately_then_scored_words_before_tutor_reply", async () => {
  // Arrange
  const speak = stubMicrophone();
  let controller!: ReadableStreamDefaultController<Uint8Array>;
  const encoder = new TextEncoder();
  const stream = new ReadableStream<Uint8Array>({
    start(c) {
      controller = c;
    },
  });

  const fetchMock = vi.fn((url: string) => {
    if (url === "/api/voice/chat") {
      return Promise.resolve({
        ok: true,
        status: 200,
        headers: new Headers({ "content-type": "application/x-ndjson" }),
        body: stream,
      } as unknown as Response);
    }
    if (url === "/api/voice/transcribe") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({ transcript: "Ship is big" }),
      } as Response);
    }
    return Promise.resolve({
      ok: true,
      status: 200,
      json: async () => ({}),
    } as Response);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  // Act 1: record and stop
  fireEvent.click(screen.getByRole("button", { name: "Record audio" }));
  const stopButton = await screen.findByRole("button", { name: "Stop recording" });
  speak();
  fireEvent.click(stopButton);

  // Assert 1: Replay button and thinking bubble are immediately visible
  expect(await screen.findByRole("button", { name: "Replay recording" })).toBeVisible();
  expect(screen.getByText("Tutor is thinking...")).toBeVisible();

  // Act 2: emit saved + scored while Tutor is still thinking
  controller.enqueue(
    encoder.encode(
      `${JSON.stringify({ type: "saved", audio_path: "audio/20261228T230000Z_11223344.wav" })}\n`,
    ),
  );
  controller.enqueue(
    encoder.encode(
      `${JSON.stringify({
        type: "scored",
        pronunciation_status: "checked",
        words: [
          { word: "Ship", error: 0.8, wrong: true, expected: "ʃɪp", heard: "ʃiːp" },
          { word: "is", error: 0.0, wrong: false, expected: "ɪz", heard: "ɪz" },
          { word: "big", error: 0.0, wrong: false, expected: "bɪɡ", heard: "bɪɡ" },
        ],
      })}\n`,
    ),
  );

  // Assert 2: scored words strip appears while Tutor is still thinking
  const strip = await screen.findByLabelText("Pronunciation word scores");
  expect(strip).toHaveTextContent("Ship");
  expect(strip.querySelector('[data-word-wrong="true"]')).toHaveTextContent("Ship");
  expect(screen.getByText("Tutor is thinking...")).toBeVisible();

  // Act 3: emit final reply and close stream
  controller.enqueue(
    encoder.encode(
      `${JSON.stringify({
        type: "reply",
        reply: "Focus on the short vowel in ship.",
        transcript: "Ship is big",
        audio_path: "audio/20261228T230000Z_11223344.wav",
        model: "google/gemini-3.8-flash",
        pronunciation_status: "checked",
        words: [
          { word: "Ship", error: 0.8, wrong: true, expected: "ʃɪp", heard: "ʃiːp" },
          { word: "is", error: 0.0, wrong: false, expected: "ɪz", heard: "ɪz" },
          { word: "big", error: 0.0, wrong: false, expected: "bɪɡ", heard: "bɪɡ" },
        ],
      })}\n`,
    ),
  );
  controller.close();

  // Assert 3: tutor reply appears and thinking bubble clears
  expect(await screen.findByText("Focus on the short vowel in ship.")).toBeVisible();
  expect(screen.queryByText("Tutor is thinking...")).toBeNull();
});

test("test_app_when_models_warming_up_shows_loading_indicator_until_ready", async () => {
  // Arrange
  const fetchMock = vi.fn((url: string) => {
    if (url === "/api/status/models") {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: async () => ({ loading: true, step: "Loading phonetic model" }),
      } as Response);
    }
    return Promise.resolve({
      ok: true,
      status: 200,
      json: async () => ({}),
    } as Response);
  });
  vi.stubGlobal("fetch", fetchMock);

  // Act
  render(<App />);

  // Assert
  expect(await screen.findByText("Loading speech models…")).toBeVisible();
});
