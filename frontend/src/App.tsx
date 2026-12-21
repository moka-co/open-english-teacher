import { FormEvent, KeyboardEvent, useState } from "react";

import {
  ChatApiError,
  type ChatMessage,
  sendChatMessages,
  startPracticeSession,
} from "./api/chat";
import { MarkdownMessage } from "./components/MarkdownMessage";

type SidebarSection = "home" | "review" | "statistics";

interface ChatErrorState {
  message: string;
  tip?: string;
}

const SUGGESTED_PROMPT = "Let's practise B2 travel pronunciation";
const PHRASE_REQUEST_PROMPT =
  "Yes, please give me a British English phrase to say out loud.";

const NAV_ITEMS: { id: SidebarSection; label: string }[] = [
  { id: "home", label: "Home" },
  { id: "review", label: "Review" },
  { id: "statistics", label: "Statistics" },
];

const PLACEHOLDER_SECTIONS: Record<
  Exclude<SidebarSection, "home">,
  { title: string; description: string }
> = {
  review: {
    title: "Review",
    description:
      "Spaced-repetition word lists and pronunciation feedback reviews will be available in an upcoming milestone.",
  },
  statistics: {
    title: "Statistics",
    description:
      "Session history, accuracy trends, and phoneme progress charts will be available in an upcoming milestone.",
  },
};

export default function App() {
  const [activeSection, setActiveSection] = useState<SidebarSection>("home");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ChatErrorState | null>(null);
  const [activeModel, setActiveModel] = useState<string | null>(null);

  const canSend = input.trim().length > 0 && !isLoading;

  function applyApiError(err: unknown) {
    if (err instanceof ChatApiError) {
      setError({ message: err.message, tip: err.tip });
    } else {
      setError({
        message: "Something went wrong while contacting the tutor.",
        tip: "Please try again or check the backend server.",
      });
    }
  }

  async function submitMessage(rawText: string) {
    const trimmed = rawText.trim();
    if (!trimmed || isLoading) {
      return;
    }

    const nextMessages: ChatMessage[] = [
      ...messages,
      { role: "user", content: trimmed },
    ];

    setMessages(nextMessages);
    setInput("");
    setError(null);
    setIsLoading(true);

    try {
      const data = await sendChatMessages(nextMessages);
      setActiveModel(data.model);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: data.reply },
      ]);
    } catch (err) {
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  async function handleStartPractice() {
    if (isLoading) {
      return;
    }
    setError(null);
    setIsLoading(true);

    try {
      const data = await startPracticeSession();
      setActiveModel(data.model);
      setMessages([{ role: "assistant", content: data.reply }]);
    } catch (err) {
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void submitMessage(input);
  }

  function handleKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (canSend) {
        void submitMessage(input);
      }
    }
  }

  function handleNewSession() {
    setMessages([]);
    setInput("");
    setError(null);
    setActiveSection("home");
  }

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-5">
        <div className="mb-6 flex items-center justify-between">
          <span className="inline-block rounded-md bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
            B2 First
          </span>
        </div>

        <button
          type="button"
          onClick={handleNewSession}
          className="mb-6 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-left text-sm font-medium text-slate-800 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
        >
          New session
        </button>

        <nav aria-label="Primary" className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveSection(item.id)}
                aria-current={isActive ? "page" : undefined}
                className={`w-full rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  isActive
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
              </button>
            );
          })}
        </nav>
      </aside>

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 items-center justify-between border-b border-slate-200 bg-white px-8 py-5">
          <div>
            <h1 className="text-xl font-semibold tracking-tight text-slate-900">
              Open English Teacher
            </h1>
            <p className="mt-0.5 text-sm text-slate-600">
              Cambridge B2 First pronunciation practice
            </p>
          </div>
          {activeModel && (
            <span className="rounded-full border border-blue-200 bg-blue-50 px-3 py-1 text-xs font-medium text-blue-700">
              Connected · {activeModel}
            </span>
          )}
        </header>

        {activeSection !== "home" ? (
          <div className="flex-1 overflow-y-auto p-8">
            <section className="mx-auto max-w-2xl rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h2 className="text-lg font-semibold text-slate-900">
                {PLACEHOLDER_SECTIONS[activeSection].title}
              </h2>
              <p className="mt-2 text-sm text-slate-600">
                {PLACEHOLDER_SECTIONS[activeSection].description}
              </p>
            </section>
          </div>
        ) : (
          <div className="flex min-h-0 flex-1 flex-col">
            <div className="flex-1 overflow-y-auto px-8 py-6">
              <div className="mx-auto flex max-w-3xl flex-col gap-4">
                {messages.length === 0 ? (
                  <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
                    <h2 className="text-base font-semibold text-slate-900">
                      Start your British English session
                    </h2>
                    <p className="mt-2 text-sm text-slate-600">
                      Practise Cambridge B2 First vocabulary and pronunciation
                      with your AI tutor. Try starting with:
                    </p>
                    <p className="mt-3 rounded-lg border border-blue-100 bg-blue-50 px-3.5 py-2.5 text-sm font-medium text-blue-800">
                      &ldquo;{SUGGESTED_PROMPT}&rdquo;
                    </p>
                    <div className="mt-4 flex flex-wrap gap-3">
                      <button
                        type="button"
                        disabled={isLoading}
                        onClick={() => void handleStartPractice()}
                        className="rounded-xl bg-blue-600 px-4 py-2 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                      >
                        Start practice
                      </button>
                      <button
                        type="button"
                        disabled={isLoading}
                        onClick={() => void submitMessage(PHRASE_REQUEST_PROMPT)}
                        className="rounded-xl border border-blue-200 bg-white px-4 py-2 text-sm font-medium text-blue-700 transition hover:bg-blue-50 disabled:cursor-not-allowed disabled:border-slate-200 disabled:text-slate-400"
                      >
                        Give me a phrase to say out loud
                      </button>
                    </div>
                  </section>
                ) : (
                  messages.map((message, index) => {
                    const isUser = message.role === "user";
                    return (
                      <div
                        key={index}
                        className={`flex flex-col ${
                          isUser ? "items-end" : "items-start"
                        }`}
                      >
                        <span className="mb-1 text-xs font-semibold text-slate-500">
                          {isUser ? "You" : "Tutor"}
                        </span>
                        <div
                          className={`max-w-xl rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                            isUser
                              ? "whitespace-pre-wrap bg-blue-600 text-white"
                              : "border border-slate-200 bg-white text-slate-800 shadow-xs"
                          }`}
                        >
                          {isUser ? (
                            message.content
                          ) : (
                            <MarkdownMessage content={message.content} />
                          )}
                        </div>
                      </div>
                    );
                  })
                )}

                {isLoading && (
                  <div className="flex flex-col items-start">
                    <span className="mb-1 text-xs font-semibold text-slate-500">
                      Tutor
                    </span>
                    <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm text-slate-500 shadow-xs">
                      Tutor is thinking...
                    </div>
                  </div>
                )}

                {messages.length > 0 && !isLoading && (
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() => void submitMessage(PHRASE_REQUEST_PROMPT)}
                      className="rounded-full border border-blue-200 bg-white px-3.5 py-1.5 text-xs font-medium text-blue-700 transition hover:bg-blue-50"
                    >
                      Give me a phrase to say out loud
                    </button>
                  </div>
                )}

                {error && (
                  <div
                    role="alert"
                    className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800"
                  >
                    <p className="font-semibold">{error.message}</p>
                    {error.tip && <p className="mt-1 text-red-800">{error.tip}</p>}
                  </div>
                )}
              </div>
            </div>

            <div className="shrink-0 border-t border-slate-200 bg-white px-8 py-4">
              <form
                onSubmit={handleSubmit}
                className="mx-auto flex max-w-3xl items-end gap-3"
              >
                <textarea
                  aria-label="Message"
                  rows={2}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder={`Ask your tutor... e.g. "${SUGGESTED_PROMPT}"`}
                  className="flex-1 resize-none rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
                <button
                  type="submit"
                  disabled={!canSend}
                  className="rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-medium text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                >
                  Send
                </button>
              </form>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}
