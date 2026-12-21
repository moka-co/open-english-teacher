import { useState } from "react";

import {
  ChatApiError,
  type ChatMessage,
  sendChatMessages,
} from "./api/chat";
import { logUserAction } from "./api/events";
import { ChatComposer } from "./components/ChatComposer";
import { type ChatErrorState, ChatThread } from "./components/ChatThread";
import { Sidebar, type SidebarSection } from "./components/Sidebar";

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

  function handleSelectSection(section: SidebarSection) {
    setActiveSection(section);
    logUserAction("sidebar_section_selected", { section });
  }

  function handleNewSession() {
    setMessages([]);
    setInput("");
    setError(null);
    setActiveSection("home");
    logUserAction("new_session_clicked");
  }

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activeSection={activeSection}
        onSelectSection={handleSelectSection}
        onNewSession={handleNewSession}
      />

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
            <ChatThread
              messages={messages}
              isLoading={isLoading}
              error={error}
            />
            <ChatComposer
              value={input}
              canSend={canSend}
              onChange={setInput}
              onSubmit={() => void submitMessage(input)}
            />
          </div>
        )}
      </main>
    </div>
  );
}
