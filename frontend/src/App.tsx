import { useEffect, useState } from "react";

import {
  ChatApiError,
  type ChatMessage,
  sendChatMessages,
} from "./api/chat";
import { logUserAction } from "./api/events";
import { sendVoiceChat, transcribeVoice } from "./api/voice";
import {
  type ActiveSessionPayload,
  type SessionSummary,
  activateSession,
  clearCurrentSession,
  deleteAllSessions,
  deleteSession,
  fetchCurrentSession,
} from "./api/sessions";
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
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ChatErrorState | null>(null);
  const [activeModel, setActiveModel] = useState<string | null>(null);

  const canSend = input.trim().length > 0 && !isLoading;

  function applySessionPayload(payload: ActiveSessionPayload) {
    if (!payload?.session || !Array.isArray(payload.messages)) {
      return;
    }
    setActiveSessionId(payload.session.id);
    setMessages(payload.messages);
    setSessions(Array.isArray(payload.sessions) ? payload.sessions : []);
  }

  useEffect(() => {
    let cancelled = false;
    void fetchCurrentSession()
      .then((payload) => {
        if (!cancelled) {
          applySessionPayload(payload);
        }
      })
      .catch(() => {
        // Keep empty chat state if session endpoint is unreachable in isolated tests.
      });
    return () => {
      cancelled = true;
    };
  }, []);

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

  function refreshSessionList() {
    if (activeSessionId === null) {
      return;
    }
    void fetchCurrentSession()
      .then((payload) => {
        if (Array.isArray(payload?.sessions)) {
          setSessions(payload.sessions);
        }
      })
      .catch(() => {});
  }

  async function handleVoiceRecorded(wavBase64: string) {
    const priorMessages = messages;
    const spoken = (transcript: string | null): ChatMessage => ({
      role: "user",
      content: `🎤 ${transcript || "Voice message"}`,
    });
    setMessages([...priorMessages, spoken(null)]);
    setError(null);
    setIsLoading(true);

    // Runs alongside the tutor's reply so your words show while it is thinking.
    let quickTranscript: string | null = null;
    let replied = false;
    void transcribeVoice(wavBase64)
      .then((transcript) => {
        quickTranscript = transcript;
        if (transcript && !replied) {
          setMessages([...priorMessages, spoken(transcript)]);
        }
      })
      .catch(() => {});

    try {
      const data = await sendVoiceChat(wavBase64, priorMessages, activeSessionId);
      replied = true;
      setActiveModel(data.model);
      setMessages([
        ...priorMessages,
        {
          ...spoken(data.transcript || quickTranscript),
          audio_path: data.audio_path,
        },
        {
          role: "assistant",
          content: data.reply,
          ...(data.examples?.length ? { examples: data.examples } : {}),
        },
      ]);
      refreshSessionList();
    } catch (err) {
      replied = true;
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  const { isRecording, toggleRecording } = useVoiceRecorder({
    onRecorded: handleVoiceRecorded,
    onError: setError,
  });

  async function handleClearSession(actionName: string) {
    if (isLoading) {
      return;
    }
    setInput("");
    setError(null);
    setActiveSection("home");
    setIsLoading(true);
    try {
      const payload = await clearCurrentSession();
      applySessionPayload(payload);
      logUserAction(actionName, {}, payload.session?.id ?? null);
    } catch {
      setMessages([]);
    } finally {
      setIsLoading(false);
    }
  }

  async function submitMessage(rawText: string) {
    const trimmed = rawText.trim();
    if (!trimmed || isLoading) {
      return;
    }

    if (trimmed.toLowerCase() === "/clear") {
      await handleClearSession("slash_clear_submitted");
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
      const data = await sendChatMessages(nextMessages, activeSessionId);
      setActiveModel(data.model);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: data.reply,
          ...(data.examples?.length ? { examples: data.examples } : {}),
        },
      ]);
      refreshSessionList();
    } catch (err) {
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSelectSection(section: SidebarSection) {
    setActiveSection(section);
    logUserAction("sidebar_section_selected", { section }, activeSessionId);
  }

  async function handleSelectSession(sessionId: number) {
    if (isLoading) {
      return;
    }
    setError(null);
    setActiveSection("home");
    try {
      const payload = await activateSession(sessionId);
      applySessionPayload(payload);
    } catch (err) {
      applyApiError(err);
    }
  }

  async function handleDeleteSession(sessionId: number) {
    if (isLoading) {
      return;
    }
    setError(null);
    try {
      const payload = await deleteSession(sessionId);
      applySessionPayload(payload);
    } catch (err) {
      applyApiError(err);
    }
  }

  async function handleDeleteAllSessions() {
    if (isLoading) {
      return;
    }
    setError(null);
    try {
      const payload = await deleteAllSessions();
      applySessionPayload(payload);
    } catch (err) {
      applyApiError(err);
    }
  }

  return (
    <div className="flex h-screen bg-slate-50 text-slate-900">
      <Sidebar
        activeSection={activeSection}
        sessions={sessions}
        activeSessionId={activeSessionId}
        onSelectSection={handleSelectSection}
        onNewSession={() => void handleClearSession("new_session_clicked")}
        onSelectSession={(id) => void handleSelectSession(id)}
        onDeleteSession={(id) => void handleDeleteSession(id)}
        onDeleteAllSessions={() => void handleDeleteAllSessions()}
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
              sessionId={activeSessionId}
            />
            <ChatComposer
              value={input}
              canSend={canSend}
              isLoading={isLoading}
              isRecording={isRecording}
              onChange={setInput}
              onSubmit={() => void submitMessage(input)}
              onToggleRecording={toggleRecording}
            />
          </div>
        )}
      </main>
    </div>
  );
}
