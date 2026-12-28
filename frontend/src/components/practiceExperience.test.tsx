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

  // Act
  fireEvent.click(within(card).getByRole("button", { name: "Hide" }));

  // Assert
  expect(screen.queryByRole("region", { name: "Practice sentence" })).toBeNull();
  expect(screen.getByRole("button", { name: "Record audio" })).toBeVisible();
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
