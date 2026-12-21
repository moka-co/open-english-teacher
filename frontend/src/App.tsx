import { FormEvent, KeyboardEvent, useCallback, useRef, useState } from "react";

import {
  ChatApiError,
  type ChatMessage,
  sendChatMessages,
} from "./api/chat";
import { sendVoiceChat } from "./api/voice";
import { useVoiceRecorder } from "./audio/useVoiceRecorder";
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

  const messagesRef = useRef<ChatMessage[]>(messages);
  messagesRef.current = messages;

  const canSend = input.trim().length > 0 && !isLoading;

  const applyApiError = useCallback((err: unknown) => {
    if (err instanceof ChatApiError) {
      setError({ message: err.message, tip: err.tip });
    } else {
      setError({
        message: "Something went wrong while contacting the tutor.",
        tip: "Please try again or check the backend server.",
      });
    }
  }, []);

  const handleVoiceRecorded = useCallback(
    async (wavBase64: string) => {
      const priorMessages = messagesRef.current;
      const nextMessages: ChatMessage[] = [
        ...priorMessages,
        { role: "user", content: "🎤 Voice message" },
      ];

      setMessages(nextMessages);
      setError(null);
      setIsLoading(true);

      try {
        const data = await sendVoiceChat(wavBase64, priorMessages);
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
    },
    [applyApiError],
  );

  const { isRecording, toggleRecording } = useVoiceRecorder({
    onRecorded: handleVoiceRecorded,
    onError: setError,
  });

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
      <Sidebar
        activeSection={activeSection}
        onSelectSection={setActiveSection}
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
              input={input}
              canSend={canSend}
              isLoading={isLoading}
              isRecording={isRecording}
              onInputChange={setInput}
              onSubmit={handleSubmit}
              onKeyDown={handleKeyDown}
              onToggleRecording={toggleRecording}
            />
          </div>
        )}
      </main>
    </div>
  );
}
