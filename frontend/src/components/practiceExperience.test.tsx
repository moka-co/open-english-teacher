import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "../App";
import type { ChatMessage } from "../api/chat";
import { ChatThread } from "./ChatThread";
import { Sidebar } from "./Sidebar";

const SENTENCE = "The weather was rather cold.";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const session = (id: number, topic: string | null = null) => ({
  id,
  title: `2${id} Dec, 10:00`,
  topic,
  started_at: "2026-12-21T10:00:00Z",
  ended_at: null,
  minutes_active: null,
  message_count: 1,
});

function stubApi(overrides: Record<string, unknown> = {}) {
  const payloads: Record<string, unknown> = {
    "/api/sessions/current": { session: session(1), messages: [], sessions: [session(1)] },
    "/api/chat": { reply: "Here you are.", model: "fake" },
    ...overrides,
  };
  const fetchMock = vi.fn<typeof fetch>(async (input) => ({
    ok: true,
    status: 200,
    json: async () => payloads[String(input)] ?? {},
  }) as Response);
  vi.stubGlobal("fetch", fetchMock);
  const chatBody = () => {
    const call = fetchMock.mock.calls.find(([url]) => String(url) === "/api/chat");
    return call ? JSON.parse(String(call[1]?.body)) : null;
  };
  return { chatBody };
}

const currentSentence = {
  sentence: {
    id: 4,
    topic: "travel and holidays",
    text: SENTENCE,
    difficulty: "easy",
    is_review: false,
    attempt: 2,
    max_attempts: 3,
  },
};

test("test_practice_card_when_sentence_active_shows_sentence_try_and_only_microphone", async () => {
  // Arrange
  stubApi({ "/api/practice/current?session_id=1": currentSentence });

  // Act
  render(<App />);
  const card = await screen.findByRole("region", { name: "Practice sentence" });

  // Assert
  expect(within(card).getByText("Try 2 of 3")).toBeVisible();
  expect(within(card).getByRole("button", { name: `Pronounce phrase: ${SENTENCE}` })).toBeVisible();
  expect(within(card).getByRole("button", { name: "Record audio" })).toBeVisible();
  expect(screen.getAllByRole("button", { name: "Record audio" })).toHaveLength(1);

  expect(screen.queryByRole("textbox", { name: "Message" })).toBeNull();
  expect(screen.queryByLabelText("Topic")).toBeNull();

  // Act
  fireEvent.click(within(card).getByRole("button", { name: "Type instead" }));

  // Assert
  expect(screen.queryByRole("region", { name: "Practice sentence" })).toBeNull();
  expect(screen.getByRole("textbox", { name: "Message" })).toHaveFocus();
  expect(screen.getByRole("button", { name: "Record audio" })).toBeVisible();

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Back to the sentence" }));

  // Assert
  expect(screen.getByRole("region", { name: "Practice sentence" })).toBeVisible();
});

const reading = (wrong: string[], audio: string): ChatMessage => ({
  role: "user",
  content: "🎤 the weather was rather cold",
  audio_path: audio,
  words: ["the", "weather", "was", "rather", "cold"].map((word) => ({
    word,
    error: 0,
    wrong: wrong.includes(word),
    expected: `exp-${word}`,
    heard: `hrd-${word}`,
  })),
});

const proposal: ChatMessage = { role: "assistant", content: `Read this: "${SENTENCE}"` };

test("test_practice_card_when_sentence_was_read_shows_wrong_words_on_the_sentence", async () => {
  // Arrange
  stubApi({
    "/api/practice/current?session_id=1": currentSentence,
    "/api/sessions/current": {
      session: session(1),
      messages: [proposal, reading(["weather"], "audio/a.wav")],
      sessions: [session(1)],
    },
  });
  render(<App />);
  const card = await screen.findByRole("region", { name: "Practice sentence" });

  // Act
  fireEvent.click(within(card).getByRole("button", { name: "Compare the sounds of weather" }));

  // Assert
  const details = within(card).getByRole("group", { name: "Sounds in weather" });
  expect(details).toHaveTextContent("/exp-weather/");
  expect(details).toHaveTextContent("/hrd-weather/");
  expect(within(details).getByRole("button", { name: "Replay recording" })).toBeVisible();
  expect(screen.queryByLabelText("Pronunciation word scores")).toBeNull();
  expect(screen.getByRole("button", { name: "Read aloud · 1 word to improve" })).toBeVisible();
});

test.each([
  { wrong: ["front", "row"], right: [] },
  { wrong: ["row"], right: ["front"] },
])(
  "test_practice_card_when_hyphenated_word_is_wrong_offers_each_part ($wrong)",
  async ({ wrong, right }) => {
    // Arrange
    const text = "We booked “front-row” tickets.";
    const attempt = reading([], "audio/a.wav");
    attempt.words = ["we", "booked", "front", "row", "tickets"].map((word) => ({
      word,
      error: 0,
      wrong: wrong.includes(word),
      expected: `exp-${word}`,
      heard: `hrd-${word}`,
    }));
    stubApi({
      "/api/practice/current?session_id=1": {
        sentence: { ...currentSentence.sentence, text },
      },
      "/api/sessions/current": {
        session: session(1),
        messages: [attempt],
        sessions: [session(1)],
      },
    });
    render(<App />);
    const card = await screen.findByRole("region", { name: "Practice sentence" });

    for (const word of wrong) {
      // Act
      fireEvent.click(within(card).getByRole("button", { name: `Compare the sounds of ${word}` }));

      // Assert
      expect(within(card).getByRole("group", { name: `Sounds in ${word}` })).toHaveTextContent(
        `/exp-${word}/`,
      );
    }
    for (const word of right) {
      expect(within(card).getByRole("button", { name: `Pronounce word: ${word}` })).toBeVisible();
    }
    expect(card).toHaveTextContent("“front-row”");
  },
);

test("test_practice_card_when_red_word_clicked_plays_its_british_sound_each_time", async () => {
  // Arrange
  const played: string[] = [];
  vi.stubGlobal(
    "Audio",
    class {
      constructor(src: string) {
        played.push(src);
      }
      play = async () => {};
      pause = () => {};
    },
  );
  stubApi({
    "/api/practice/current?session_id=1": currentSentence,
    "/api/sessions/current": {
      session: session(1),
      messages: [proposal, reading(["weather", "cold"], "audio/a.wav")],
      sessions: [session(1)],
    },
  });
  render(<App />);
  const open = (word: string) =>
    fireEvent.click(screen.getByRole("button", { name: `Compare the sounds of ${word}` }));
  await screen.findByRole("button", { name: "Compare the sounds of weather" });

  // Act 1
  open("weather");

  // Assert 1
  const url = (word: string) => `/api/voice/pronounce?text=${word}&session_id=1`;
  await waitFor(() => expect(played).toEqual([url("weather")]));

  // Act 2
  open("cold");

  // Assert 2
  await waitFor(() => expect(played).toEqual([url("weather"), url("cold")]));
});

test("test_chat_thread_when_a_word_was_heard_differently_still_shortens_the_reading", () => {
  // Arrange
  const misheard = reading(["weather"], "audio/a.wav");
  misheard.words![4].word = "gold";

  // Act
  render(
    <ChatThread
      messages={[proposal, misheard]}
      isLoading={false}
      error={null}
      currentSentence={SENTENCE}
      attemptOnCard={1}
    />,
  );

  // Assert
  expect(screen.getByRole("button", { name: "Read aloud · 1 word to improve" })).toBeVisible();
  expect(screen.queryByLabelText("Pronunciation word scores")).toBeNull();
});

test("test_chat_thread_when_sentence_read_twice_shortens_the_older_try_until_opened", () => {
  // Arrange
  const messages = [
    proposal,
    reading(["weather"], "audio/a.wav"),
    { role: "assistant", content: "Again, please." } as ChatMessage,
    reading(["cold"], "audio/b.wav"),
  ];
  render(<ChatThread messages={messages} isLoading={false} error={null} />);
  expect(screen.getAllByLabelText("Pronunciation word scores")).toHaveLength(1);

  // Act
  fireEvent.click(screen.getByRole("button", { name: "Read aloud · 1 word to improve" }));

  // Assert
  expect(screen.getAllByLabelText("Pronunciation word scores")).toHaveLength(2);
});

test("test_chat_thread_when_voice_message_is_free_speech_keeps_its_words", () => {
  // Arrange
  const messages: ChatMessage[] = [
    { role: "assistant", content: "How are you today?" },
    reading(["weather"], "audio/a.wav"),
    { role: "assistant", content: "I see." },
    reading([], "audio/b.wav"),
  ];

  // Act
  render(<ChatThread messages={messages} isLoading={false} error={null} />);

  // Assert
  expect(screen.getAllByLabelText("Pronunciation word scores")).toHaveLength(2);
});

test("test_chat_thread_when_example_is_a_word_just_marked_wrong_does_not_repeat_it", () => {
  // Arrange
  const messages: ChatMessage[] = [
    proposal,
    reading(["weather"], "audio/a.wav"),
    { role: "assistant", content: "Good effort.", examples: ["weather", "thought", SENTENCE] },
  ];

  // Act
  render(<ChatThread messages={messages} isLoading={false} error={null} />);

  // Assert
  expect(screen.queryByRole("button", { name: "Pronounce weather" })).toBeNull();
  expect(screen.queryByRole("button", { name: `Pronounce phrase: ${SENTENCE}` })).toBeNull();
  expect(screen.getByRole("button", { name: "Pronounce thought" })).toBeVisible();
});

test("test_top_bar_when_connected_does_not_show_the_model_name", async () => {
  // Arrange
  stubApi();
  render(<App />);

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "Start practising" }));
  await screen.findByText("Here you are.");

  // Assert
  expect(screen.queryByText(/Connected/)).toBeNull();
});

test("test_home_when_start_practising_clicked_asks_tutor_for_a_sentence", async () => {
  // Arrange
  const { chatBody } = stubApi();
  render(<App />);

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "Start practising" }));

  // Assert
  expect(await screen.findByText("Here you are.")).toBeVisible();
  expect(chatBody().messages[0].content).toMatch(/sentence to practise/);
});

test("test_home_when_reviews_are_due_shows_count_in_sidebar_and_opens_review", async () => {
  // Arrange
  const card = {
    id: 1,
    topic: "sport",
    text: SENTENCE,
    difficulty: "easy",
    wrong_words: ["weather"],
    review_step: 0,
    interval_label: "24 hours",
    next_review_at: "2026-12-22T09:00:00Z",
    attempts_today: 0,
    max_attempts_per_day: 3,
    remaining_attempts_today: 3,
  };
  stubApi({ "/api/review/due": { due_cards: [card], upcoming_count: 0, next_due_at: null } });
  render(<App />);

  // Act
  const start = await screen.findByRole("button", { name: "Review 1 sentence" });
  expect(screen.getByRole("button", { name: "Review, 1 due" })).toBeVisible();
  fireEvent.click(start);

  // Assert
  expect(await screen.findByRole("heading", { name: "Review" })).toBeVisible();
});

test("test_statistics_when_practise_these_clicked_sends_focus_words_to_tutor", async () => {
  // Arrange
  const { chatBody } = stubApi({
    "/api/statistics": {
      last_session: null,
      current_session: null,
      totals: { minutes_active: 0 },
      topics: [],
      missing_topics: [],
      difficult_words: [{ word: "weather", phonemes: "w", status: "wrong", times_wrong: 5 }],
    },
  });
  render(<App />);
  await screen.findByRole("button", { name: session(1).title });
  fireEvent.click(screen.getByRole("button", { name: "Statistics" }));

  // Act
  fireEvent.click(await screen.findByRole("button", { name: "Practise these" }));

  // Assert
  await waitFor(() => expect(chatBody()?.focus_words).toEqual(["weather"]));
  expect(await screen.findByText("Here you are.")).toBeVisible();
});

const noop = () => {};

function renderSidebar(props: Partial<Parameters<typeof Sidebar>[0]> = {}) {
  return render(
    <Sidebar
      activeSection="home"
      sessions={[session(1, "travel and holidays"), session(2)]}
      activeSessionId={1}
      onSelectSection={noop}
      onNewSession={noop}
      onSelectSession={noop}
      onDeleteSession={noop}
      {...props}
    />,
  );
}

test("test_sidebar_when_deleting_one_chat_asks_first_and_can_be_cancelled", () => {
  // Arrange
  const onDeleteSession = vi.fn();
  renderSidebar({ onDeleteSession });
  const deleteButton = () => screen.getByRole("button", { name: "Delete conversation 22 Dec, 10:00" });

  // Act
  fireEvent.click(deleteButton());
  expect(screen.getByText(/topic progress and reviews/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(onDeleteSession).not.toHaveBeenCalled();
  fireEvent.click(deleteButton());
  fireEvent.click(screen.getByRole("button", { name: "Confirm delete conversation" }));

  // Assert
  expect(onDeleteSession).toHaveBeenCalledWith(2);
});

test("test_sidebar_when_chat_has_topic_names_it_by_topic_and_date", () => {
  // Arrange
  const name = "Travel and holidays 21 Dec, 10:00";

  // Act
  renderSidebar();

  // Assert
  expect(screen.getByRole("button", { name })).toBeVisible();
});

test("test_sidebar_when_history_collapsed_hides_chats_and_remembers_it", () => {
  // Arrange
  localStorage.clear();
  const { unmount } = renderSidebar();

  // Act
  fireEvent.click(screen.getByRole("button", { name: "History" }));

  // Assert
  expect(screen.queryByRole("button", { name: "22 Dec, 10:00" })).toBeNull();
  unmount();
  renderSidebar();
  expect(screen.getByRole("button", { name: "History" })).toHaveAttribute("aria-expanded", "false");
  localStorage.clear();
});

test("test_chat_thread_when_message_arrives_follows_unless_reader_scrolled_up", () => {
  // Arrange
  vi.spyOn(HTMLElement.prototype, "scrollHeight", "get").mockReturnValue(1000);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(300);
  const tutor = (content: string): ChatMessage => ({ role: "assistant", content });
  const first = [tutor("One")];
  const { rerender } = render(<ChatThread messages={first} isLoading={false} error={null} />);
  const log = screen.getByRole("log");
  expect(log.scrollTop).toBe(1000);

  // Act 1: the reader scrolls up, then a tutor reply arrives
  log.scrollTop = 100;
  fireEvent.scroll(log);
  const second = [...first, tutor("Two")];
  rerender(<ChatThread messages={second} isLoading={false} error={null} />);

  // Assert 1
  expect(log.scrollTop).toBe(100);

  // Act 2: the student sends a message
  rerender(
    <ChatThread
      messages={[...second, { role: "user", content: "Three" }]}
      isLoading={false}
      error={null}
    />,
  );

  // Assert 2
  expect(log.scrollTop).toBe(1000);
});

test("test_chat_thread_when_words_scored_shows_them_once_with_next_mistakes_and_sound_details", () => {
  // Arrange
  const words = Array.from({ length: 12 }, (_, index) => {
    const wrong = [1, 2, 10].includes(index);
    return { word: `word${index}`, error: 0, wrong, expected: `exp${index}`, heard: `hrd${index}` };
  });
  const spoken = words.map((item) => item.word).join(" ");
  render(
    <ChatThread
      messages={[{ role: "user", content: `🎤 ${spoken}`, words, audio_path: "audio/a.wav" }]}
      isLoading={false}
      error={null}
    />,
  );

  // Act
  fireEvent.click(screen.getByRole("button", { name: "word1" }));

  // Assert
  expect(screen.queryByText(`🎤 ${spoken}`)).toBeNull();
  expect(screen.getByText("1 more word to work on next")).toBeVisible();
  const details = screen.getByRole("group", { name: "Sounds in word1" });
  expect(details).toHaveTextContent("/exp1/");
  expect(details).toHaveTextContent("/hrd1/");
  expect(within(details).getByRole("button", { name: "Pronounce word1" })).toBeVisible();
  expect(within(details).getByRole("button", { name: "Replay recording" })).toBeVisible();
});

test("test_chat_thread_when_example_is_already_in_message_or_card_does_not_repeat_it", () => {
  // Arrange
  const other = "Could you check, please?";
  const messages: ChatMessage[] = [
    { role: "assistant", content: `Read: **${SENTENCE}**`, examples: [SENTENCE, "weather"] },
    { role: "assistant", content: `Read: **${other}**`, examples: [other] },
  ];

  // Act
  render(
    <ChatThread messages={messages} isLoading={false} error={null} currentSentence={SENTENCE} />,
  );

  // Assert
  expect(screen.queryByRole("button", { name: `Pronounce phrase: ${SENTENCE}` })).toBeNull();
  expect(screen.getByRole("button", { name: "Pronounce weather" })).toBeVisible();
  expect(screen.getByRole("button", { name: `Pronounce phrase: ${other}` })).toHaveTextContent(
    "Listen to the sentence",
  );
  expect(screen.queryByRole("button", { name: "Pronounce word: check" })).toBeNull();
});

test("test_chat_thread_when_sentence_passes_shows_passed_or_words_to_keep_practising", () => {
  // Arrange
  const cleanPass: ChatMessage = {
    ...reading([], "audio/clean.wav"),
    practice_passed: true,
  };
  const tryThreePass: ChatMessage = {
    ...reading(["weather", "cold"], "audio/try3.wav"),
    practice_passed: true,
    keep_practising: ["weather", "cold"],
  };

  // Act
  const { container } = render(
    <ChatThread
      messages={[
        proposal,
        cleanPass,
        { role: "assistant", content: "Well done!" },
        proposal,
        tryThreePass,
      ]}
      isLoading={false}
      error={null}
    />,
  );

  // Assert
  expect(screen.getByRole("button", { name: "Read aloud · Passed" })).toBeVisible();
  expect(screen.getByText("Passed, 2 words to keep practising")).toBeVisible();
  expect(screen.queryByText(/more .* to work on next/)).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "weather" }));
  expect(screen.getByRole("group", { name: "Sounds in weather" })).toBeVisible();
  expect(container.innerHTML).not.toMatch(/green|emerald|lime|teal/);
});
