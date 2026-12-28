import { type ReactNode, useEffect, useLayoutEffect, useRef } from "react";

import type { ChatErrorState, ChatMessage } from "../api/chat";
import type { SessionStatsSummary } from "../api/statistics";
import { LastSessionBanner } from "./LastSessionBanner";
import { MarkdownMessage } from "./MarkdownMessage";
import { plainText, PronunciationExamples } from "./PronunciationExamples";
import { ReplayButton } from "./ReplayButton";
import { ScoredWordsStrip } from "./ScoredWordsStrip";

interface ChatThreadProps {
  messages: ChatMessage[];
  isLoading: boolean;
  loadingLabel?: string;
  error: ChatErrorState | null;
  sessionId?: number | null;
  lastSession?: SessionStatsSummary | null;
  /** Sentence shown on the practice card, so the examples do not repeat it. */
  currentSentence?: string;
  /** Buttons shown while the chat is empty. */
  startActions?: ReactNode;
}

// Close enough to the bottom to count as "reading the latest message".
const FOLLOW_DISTANCE_PX = 80;

export function ChatThread({
  messages,
  isLoading,
  loadingLabel = "Tutor is thinking...",
  error,
  sessionId,
  lastSession,
  currentSentence,
  startActions,
}: ChatThreadProps) {
  const logRef = useRef<HTMLDivElement>(null);
  const isFollowingRef = useRef(true);
  const seenRef = useRef({ count: 0, sessionId });

  // Follow new messages, unless the student scrolled up to read something.
  useLayoutEffect(() => {
    const seen = seenRef.current;
    const justSent = messages.length > seen.count && messages[messages.length - 1].role === "user";
    if (justSent || seen.sessionId !== sessionId) {
      isFollowingRef.current = true;
    }
    seenRef.current = { count: messages.length, sessionId };
    if (logRef.current && isFollowingRef.current && messages.length > 0) {
      logRef.current.scrollTop = logRef.current.scrollHeight;
    }
  }, [messages, isLoading, error, sessionId]);

  // The practice card below changes the height of the chat when it appears.
  useEffect(() => {
    const log = logRef.current;
    if (!log || typeof ResizeObserver === "undefined") {
      return;
    }
    const observer = new ResizeObserver(() => {
      if (isFollowingRef.current) {
        log.scrollTop = log.scrollHeight;
      }
    });
    observer.observe(log);
    return () => observer.disconnect();
  }, []);

  return (
    <div
      ref={logRef}
      role="log"
      aria-label="Conversation"
      onScroll={({ currentTarget: log }) => {
        isFollowingRef.current =
          log.scrollHeight - log.scrollTop - log.clientHeight < FOLLOW_DISTANCE_PX;
      }}
      className="min-h-0 flex-1 overflow-y-auto px-4 py-6 md:px-8"
    >
      <div className="mx-auto flex max-w-3xl flex-col gap-4">
        {messages.length === 0 ? (
          <>
            {lastSession && <LastSessionBanner summary={lastSession} />}
            <p className="pt-12 text-center text-sm text-slate-500">
              Chat with your English tutor to start practising.
            </p>
            {startActions}
          </>
        ) : (
          messages.map((message, index) => {
            const isUser = message.role === "user";
            const examples = message.examples?.filter(
              (item) => !currentSentence || plainText(item) !== plainText(currentSentence),
            );
            return (
              <div
                key={index}
                className={`flex flex-col ${isUser ? "items-end" : "items-start"}`}
              >
                <span className="mb-1 text-xs font-semibold text-slate-500">
                  {isUser ? "You" : "Tutor"}
                </span>
                <div className="flex items-center gap-2">
                  {isUser && (message.audio_path || message.audio_url) && (
                    <ReplayButton
                      audioPath={message.audio_path}
                      audioUrl={message.audio_url}
                    />
                  )}
                  {isUser && message.words?.length ? (
                    <ScoredWordsStrip
                      words={message.words}
                      audioPath={message.audio_path}
                      audioUrl={message.audio_url}
                      sessionId={sessionId}
                    />
                  ) : (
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
                  )}
                </div>
                {!isUser && !!examples?.length && (
                  <PronunciationExamples
                    examples={examples}
                    messageText={message.content}
                    sessionId={sessionId}
                  />
                )}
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
              {loadingLabel}
            </div>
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
  );
}
