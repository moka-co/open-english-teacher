import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";

import {
  fetchAuthStatus,
  lockAuth,
  type AuthStatus,
} from "./api/auth";

import {
  ChatApiError,
  type ChatErrorState,
  type ChatMessage,
  type ChatResponse,
  sendChatMessages,
} from "./api/chat";
import { logUserAction } from "./api/events";
import {
  DEFAULT_B2_THEMES,
  type CurrentSentence,
  type Difficulty,
  type PracticeSelection,
  fetchCurrentSentence,
  fetchPracticeOptions,
} from "./api/practice";
import { fetchDueReviews } from "./api/review";
import {
  fetchStatistics,
  type SessionStatsSummary,
} from "./api/statistics";
import {
  type ModelsWarmupStatus,
  fetchModelsStatus,
  sendVoiceChat,
  transcribeVoice,
} from "./api/voice";
import {
  type ActiveSessionPayload,
  type SessionSummary,
  activateSession,
  clearCurrentSession,
  deleteSession,
  fetchCurrentSession,
} from "./api/sessions";
import { useRecordingShortcut } from "./audio/useRecordingShortcut";
import { useVoiceRecorder } from "./audio/useVoiceRecorder";
import { ChatComposer } from "./components/ChatComposer";
import { ChatThread } from "./components/ChatThread";
import { HomeStart } from "./components/HomeStart";
import { OnboardingScreen } from "./components/OnboardingScreen";
import { PinUnlockScreen } from "./components/PinUnlockScreen";
import { PracticeCard } from "./components/PracticeCard";
import { ReviewScreen } from "./components/ReviewScreen";
import { SettingsScreen } from "./components/SettingsScreen";
import { Sidebar, type SidebarSection } from "./components/Sidebar";
import { StatisticsScreen } from "./components/StatisticsScreen";
import { SpinnerIcon } from "./components/icons";
import { findLastAttempt } from "./pronunciation/reading";

function tutorMessage({ reply, examples }: ChatResponse): ChatMessage {
  return {
    role: "assistant",
    content: reply,
    examples: examples?.length ? examples : undefined,
  };
}

export default function App() {
  const [activeSection, setActiveSection] = useState<SidebarSection>("home");
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<ChatErrorState | null>(null);
  const [themes, setThemes] = useState<readonly string[]>(DEFAULT_B2_THEMES);
  const [selectedTopic, setSelectedTopic] = useState("");
  const [selectedDifficulty, setSelectedDifficulty] = useState<Difficulty | "">("");
  const [lastSession, setLastSession] = useState<SessionStatsSummary | null>(
    null,
  );
  const [modelsStatus, setModelsStatus] = useState<ModelsWarmupStatus>({
    loading: false,
    step: null,
  });

  const [dueCount, setDueCount] = useState(0);
  const [currentSentence, setCurrentSentence] = useState<CurrentSentence | null>(null);
  // The student chose to type while this sentence was waiting to be read.
  const [typingSentenceId, setTypingSentenceId] = useState<number | null>(null);
  // Raised after each tutor turn or review, to reload what the server tracks.
  const [practiceVersion, setPracticeVersion] = useState(0);
  const [isMenuOpen, setIsMenuOpen] = useState(false);
  const activeSessionIdRef = useRef<number | null>(null);
  const messageBoxRef = useRef<HTMLTextAreaElement>(null);

  const practiceSelection: PracticeSelection = {
    topic: selectedTopic || undefined,
    difficulty: selectedDifficulty || undefined,
  };

  function applySessionPayload(payload: ActiveSessionPayload) {
    if (!payload?.session || !Array.isArray(payload.messages)) {
      return;
    }
    if (payload.session.id !== activeSessionIdRef.current) {
      setCurrentSentence(null);
    }
    activeSessionIdRef.current = payload.session.id;
    setActiveSessionId(payload.session.id);
    setMessages(payload.messages);
    setSessions(Array.isArray(payload.sessions) ? payload.sessions : []);
  }

  const loadInitialData = useCallback(() => {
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
    void fetchPracticeOptions().then((loadedThemes) => {
      if (!cancelled && loadedThemes) {
        setThemes(loadedThemes);
      }
    });
    void fetchStatistics().then((stats) => {
      if (!cancelled && stats) {
        setLastSession(stats.last_session);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    void fetchAuthStatus().then((status) => {
      if (!cancelled && status) {
        setAuthStatus(status);
      }
    });
    const cancelData = loadInitialData();
    return () => {
      cancelled = true;
      cancelData();
    };
  }, [loadInitialData]);

  useEffect(() => {
    let cancelled = false;
    void fetchDueReviews().then((queue) => {
      if (!cancelled) {
        setDueCount(queue?.due_cards.length ?? 0);
      }
    });
    if (activeSessionId !== null) {
      void fetchCurrentSentence(activeSessionId).then((sentence) => {
        if (!cancelled) {
          setCurrentSentence(sentence);
        }
      });
    }
    return () => {
      cancelled = true;
    };
  }, [activeSessionId, practiceVersion]);

  useEffect(() => {
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = () => {
      void fetchModelsStatus().then((status) => {
        if (cancelled) {
          return;
        }
        setModelsStatus(status);
        if (status.loading) {
          timer = setTimeout(poll, 1500);
        }
      });
    };
    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    function handlePageHide() {
      if (typeof navigator !== "undefined" && typeof navigator.sendBeacon === "function") {
        navigator.sendBeacon("/api/sessions/end");
      } else {
        void fetch("/api/sessions/end", {
          method: "POST",
          keepalive: true,
          credentials: "include",
        }).catch(() => {});
      }
    }
    window.addEventListener("pagehide", handlePageHide);
    return () => window.removeEventListener("pagehide", handlePageHide);
  }, []);

  function applyApiError(err: unknown) {
    if (err instanceof ChatApiError && err.status === 401) {
      void fetchAuthStatus().then((status) => {
        if (status) {
          setAuthStatus(status);
        }
      });
    }
    setError(
      err instanceof ChatApiError
        ? err
        : {
            message: "Something went wrong while contacting the tutor.",
            tip: "Please try again or check the backend server.",
          },
    );
  }

  function refreshAfterPractice() {
    setPracticeVersion((version) => version + 1);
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
    const userIndex = priorMessages.length;
    const localAudioUrl = `data:audio/wav;base64,${wavBase64}`;
    const patchPendingUser = (patch: Partial<ChatMessage>) => {
      setMessages((prev) =>
        prev.map((msg, idx) => (idx === userIndex ? { ...msg, ...patch } : msg)),
      );
    };

    setMessages([
      ...priorMessages,
      {
        role: "user",
        content: "🎤 Voice message",
        audio_url: localAudioUrl,
      },
    ]);
    setError(null);
    setIsLoading(true);

    // Runs alongside the tutor's reply so your words show while it is thinking.
    let quickTranscript: string | null = null;
    let replied = false;
    void transcribeVoice(wavBase64)
      .then((transcript) => {
        quickTranscript = transcript;
        if (transcript && !replied) {
          patchPendingUser({ content: `🎤 ${transcript}` });
        }
      })
      .catch(() => {});

    try {
      const data = await sendVoiceChat(
        wavBase64,
        priorMessages,
        activeSessionId,
        practiceSelection,
        (event) => {
          if (event.type === "saved") {
            patchPendingUser({
              audio_path: event.audio_path,
              audio_url: undefined,
            });
          } else if (event.type === "scored") {
            const patch: Partial<ChatMessage> = {};
            if (event.words.length > 0) {
              patch.words = event.words;
            }
            if (event.practice_passed !== undefined) {
              patch.practice_passed = event.practice_passed;
            }
            if (event.keep_practising !== undefined) {
              patch.keep_practising = event.keep_practising;
            }
            if (Object.keys(patch).length > 0) {
              patchPendingUser(patch);
            }
          }
        },
      );
      replied = true;
      setMessages((prev) => {
        const finalTranscript = data.transcript || quickTranscript;
        const updated = prev.map((msg, idx) =>
          idx === userIndex
            ? {
                ...msg,
                content: `🎤 ${finalTranscript || "Voice message"}`,
                audio_path: data.audio_path,
                audio_url: undefined,
                words: data.words?.length ? data.words : msg.words,
                practice_passed: data.practice_passed ?? msg.practice_passed,
                keep_practising: data.keep_practising ?? msg.keep_practising,
              }
            : msg,
        );
        return [...updated, tutorMessage(data)];
      });
      refreshAfterPractice();
    } catch (err) {
      replied = true;
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  const { isRecording, toggleRecording, cancelRecording, getLevel } = useVoiceRecorder({
    onRecorded: handleVoiceRecorded,
    onError: setError,
  });
  const isUnlocked = !authStatus || (authStatus.registered && authStatus.unlocked);
  useRecordingShortcut({
    enabled: activeSection === "home" && isUnlocked && !isLoading,
    isRecording,
    toggle: toggleRecording,
    cancel: cancelRecording,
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
      void fetchStatistics().then((stats) => {
        if (stats) {
          setLastSession(stats.last_session);
        }
      });
    } catch {
      setMessages([]);
    } finally {
      setIsLoading(false);
    }
  }

  async function submitMessage() {
    const trimmed = input.trim();
    if (!trimmed || isLoading) {
      return;
    }

    if (trimmed.toLowerCase() === "/clear") {
      await handleClearSession("slash_clear_submitted");
      return;
    }

    setInput("");
    await sendText(trimmed);
  }

  async function sendText(content: string, focusWords?: string[]) {
    if (isLoading) {
      return;
    }
    const nextMessages: ChatMessage[] = [...messages, { role: "user", content }];

    setMessages(nextMessages);
    setError(null);
    setIsLoading(true);

    try {
      const data = await sendChatMessages(
        nextMessages,
        activeSessionId,
        practiceSelection,
        focusWords,
      );
      setMessages((prev) => [...prev, tutorMessage(data)]);
      refreshAfterPractice();
    } catch (err) {
      applyApiError(err);
    } finally {
      setIsLoading(false);
    }
  }

  function handleSelectSection(section: SidebarSection) {
    // The chat recorder has no visible button on the other screens.
    if (section !== "home") {
      cancelRecording();
    }
    setActiveSection(section);
    setIsMenuOpen(false);
    logUserAction("sidebar_section_selected", { section }, activeSessionId);
  }

  async function changeSession(request: () => Promise<ActiveSessionPayload>) {
    if (isLoading) {
      return;
    }
    setError(null);
    try {
      applySessionPayload(await request());
      // Deleting a chat also deletes its reviews.
      setPracticeVersion((version) => version + 1);
    } catch (err) {
      applyApiError(err);
    }
  }

  if (authStatus && !authStatus.registered) {
    return (
      <OnboardingScreen
        onComplete={(status) => {
          setAuthStatus(status);
          loadInitialData();
        }}
      />
    );
  }

  if (authStatus && !authStatus.unlocked) {
    return (
      <PinUnlockScreen
        resetPinConfigured={authStatus.reset_pin_configured}
        onUnlock={(status) => {
          setAuthStatus(status);
          loadInitialData();
        }}
      />
    );
  }

  const cardSentence =
    currentSentence && currentSentence.id !== typingSentenceId ? currentSentence : null;
  const attemptOnCard = cardSentence ? findLastAttempt(messages, cardSentence.text) : null;

  return (
    <div className="flex h-dvh bg-slate-50 text-slate-900">
      <Sidebar
        activeSection={activeSection}
        sessions={sessions}
        activeSessionId={activeSessionId}
        dueCount={dueCount}
        isOpen={isMenuOpen}
        onClose={() => setIsMenuOpen(false)}
        onSelectSection={handleSelectSection}
        onNewSession={() => {
          setIsMenuOpen(false);
          void handleClearSession("new_session_clicked");
        }}
        onSelectSession={(id) => {
          setIsMenuOpen(false);
          void changeSession(() => {
            setActiveSection("home");
            return activateSession(id);
          });
        }}
        onDeleteSession={(id) => void changeSession(() => deleteSession(id))}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2.5 md:px-8">
          <button
            type="button"
            aria-expanded={isMenuOpen}
            onClick={() => setIsMenuOpen(true)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 md:hidden"
          >
            Menu
          </button>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-base font-semibold tracking-tight text-slate-900">
              Open English Teacher
            </h1>
          </div>
          <div className="flex items-center gap-3">
            {modelsStatus.loading && (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600">
                <SpinnerIcon className="h-3 w-3" />
                Loading speech models…
              </span>
            )}
            {authStatus?.registered && authStatus?.unlocked && (
              <button
                type="button"
                onClick={() => {
                  void lockAuth().then((status) => setAuthStatus(status));
                }}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Lock
              </button>
            )}
          </div>
        </header>

        {activeSection === "review" ? (
          <ReviewScreen
            sessionId={activeSessionId}
            onReviewed={refreshAfterPractice}
          />
        ) : activeSection === "statistics" ? (
          <StatisticsScreen
            busy={isLoading}
            onPractiseWords={(words) => {
              handleSelectSection("home");
              void sendText(
                `Give me a sentence to practise these words: ${words.join(", ")}.`,
                words,
              );
            }}
          />
        ) : activeSection === "settings" ? (
          <SettingsScreen
            onDataDeleted={(payload) => {
              applySessionPayload(payload);
              setLastSession(null);
              setPracticeVersion((version) => version + 1);
            }}
          />
        ) : (
          <div className="flex min-h-0 flex-1 flex-col">
            <ChatThread
              messages={messages}
              isLoading={isLoading}
              loadingLabel={
                modelsStatus.loading
                  ? modelsStatus.step
                    ? `${modelsStatus.step}…`
                    : "Loading speech models…"
                  : undefined
              }
              error={error}
              sessionId={activeSessionId}
              lastSession={lastSession}
              currentSentence={cardSentence?.text}
              attemptOnCard={attemptOnCard}
              startActions={
                <HomeStart
                  dueCount={dueCount}
                  disabled={isLoading}
                  onStart={() => void sendText("Give me a sentence to practise, please.")}
                  onReview={() => handleSelectSection("review")}
                  onChat={() => messageBoxRef.current?.focus()}
                />
              }
            />
            {cardSentence ? (
              <PracticeCard
                key={cardSentence.id}
                sentence={cardSentence}
                attempt={attemptOnCard === null ? undefined : messages[attemptOnCard]}
                sessionId={activeSessionId}
                isRecording={isRecording}
                disabled={isLoading}
                onToggleRecording={toggleRecording}
                onCancelRecording={cancelRecording}
                getLevel={getLevel}
                onType={() => {
                  // Rendered at once, so that the message box exists and can take the focus.
                  flushSync(() => setTypingSentenceId(cardSentence.id));
                  messageBoxRef.current?.focus();
                }}
              />
            ) : (
              <ChatComposer
                value={input}
                isLoading={isLoading}
                isRecording={isRecording}
                onChange={setInput}
                onSubmit={() => void submitMessage()}
                onToggleRecording={toggleRecording}
                onCancelRecording={cancelRecording}
                getLevel={getLevel}
                onBackToSentence={currentSentence ? () => setTypingSentenceId(null) : undefined}
                messageBoxRef={messageBoxRef}
                themes={themes}
                topic={selectedTopic}
                difficulty={selectedDifficulty}
                onTopicChange={(next) => {
                  setSelectedTopic(next);
                  logUserAction(
                    "practice_topic_selected",
                    { topic: next || "auto" },
                    activeSessionId,
                  );
                }}
                onDifficultyChange={(next) => {
                  setSelectedDifficulty(next);
                  logUserAction(
                    "practice_difficulty_selected",
                    { difficulty: next || "auto" },
                    activeSessionId,
                  );
                }}
              />
            )}
          </div>
        )}
      </main>
    </div>
  );
}
