import type { ChatErrorState, ChatMessage } from "../api/chat";
import type { SessionStatsSummary } from "../api/statistics";
import { LastSessionBanner } from "./LastSessionBanner";
import { MarkdownMessage } from "./MarkdownMessage";
import { PronunciationExamples } from "./PronunciationExamples";
import { ReplayButton } from "./ReplayButton";
import { ScoredWordsStrip } from "./ScoredWordsStrip";

interface ChatThreadProps {
  messages: ChatMessage[];
  isLoading: boolean;
  loadingLabel?: string;
  error: ChatErrorState | null;
  sessionId?: number | null;
  lastSession?: SessionStatsSummary | null;
}

export function ChatThread({
  messages,
  isLoading,
  loadingLabel = "Tutor is thinking...",
  error,
  sessionId,
  lastSession,
}: ChatThreadProps) {
  return (
    <div className="flex-1 overflow-y-auto px-8 py-6">
      <div className="mx-auto flex max-w-3xl flex-col gap-4">
        {messages.length === 0 ? (
          <>
            {lastSession && <LastSessionBanner summary={lastSession} />}
            <p className="py-16 text-center text-sm text-slate-500">
              Chat with your English tutor to start practising.
            </p>
          </>
        ) : (
          messages.map((message, index) => {
            const isUser = message.role === "user";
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
                {isUser && !!message.words?.length && (
                  <ScoredWordsStrip words={message.words} />
                )}
                {!isUser && !!message.examples?.length && (
                  <PronunciationExamples
                    examples={message.examples}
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
