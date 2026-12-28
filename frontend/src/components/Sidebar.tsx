import { useState } from "react";

import { formatThemeLabel } from "../api/practice";
import type { SessionSummary } from "../api/sessions";
import { DeleteConfirmation } from "./DeleteConfirmation";
import { SettingsIcon, StrokeIcon } from "./icons";

export type SidebarSection = "home" | "review" | "statistics" | "settings";

const NAV_ITEMS: { id: SidebarSection; label: string }[] = [
  { id: "home", label: "Home" },
  { id: "review", label: "Review" },
  { id: "statistics", label: "Statistics" },
];

const HISTORY_KEY = "history-panel";

interface SidebarProps {
  activeSection: SidebarSection;
  sessions: SessionSummary[];
  activeSessionId: number | null;
  onSelectSection: (section: SidebarSection) => void;
  onNewSession: () => void;
  onSelectSession: (sessionId: number) => void;
  onDeleteSession: (sessionId: number) => void;
  dueCount?: number;
  /** On narrow windows the sidebar is a drawer that opens over the page. */
  isOpen?: boolean;
  onClose?: () => void;
}

export function Sidebar({
  activeSection,
  sessions,
  activeSessionId,
  onSelectSection,
  onNewSession,
  onSelectSession,
  onDeleteSession,
  dueCount = 0,
  isOpen = false,
  onClose,
}: SidebarProps) {
  const [confirming, setConfirming] = useState<number | null>(null);
  const [isHistoryOpen, setIsHistoryOpen] = useState(
    () => localStorage.getItem(HISTORY_KEY) !== "closed",
  );

  return (
    <>
      {isOpen && (
        <div
          aria-hidden="true"
          onClick={onClose}
          className="fixed inset-0 z-20 bg-slate-900/40 md:hidden"
        />
      )}
      <aside
        className={`${
          isOpen ? "fixed inset-y-0 left-0 z-30 flex shadow-xl" : "hidden"
        } w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-5 md:static md:flex md:shadow-none`}
      >
        <div className="mb-6 flex items-center justify-between">
          <span className="inline-block rounded-md bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
            B2 First
          </span>
          {isOpen && (
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg px-2 py-1 text-xs font-medium text-slate-600 hover:bg-slate-100 md:hidden"
            >
              Close menu
            </button>
          )}
        </div>

        <button
          type="button"
          onClick={onNewSession}
          className="mb-6 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-left text-sm font-medium text-slate-800 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
        >
          New session
        </button>

        <nav aria-label="Primary" className="space-y-1.5">
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            const badge = item.id === "review" && dueCount > 0 ? dueCount : null;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectSection(item.id)}
                aria-current={isActive ? "page" : undefined}
                aria-label={badge ? `${item.label}, ${badge} due` : undefined}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  isActive
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                }`}
              >
                {item.label}
                {badge && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-semibold ${
                      isActive ? "bg-white text-blue-700" : "bg-blue-100 text-blue-700"
                    }`}
                  >
                    {badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        {sessions.length > 0 && (
          <div className="mt-6 flex min-h-0 flex-1 flex-col border-t border-slate-200 pt-4">
            <button
              type="button"
              aria-expanded={isHistoryOpen}
              onClick={() => {
                localStorage.setItem(HISTORY_KEY, isHistoryOpen ? "closed" : "open");
                setIsHistoryOpen(!isHistoryOpen);
              }}
              className="mb-2 flex items-center justify-between rounded px-1 py-0.5 text-xs font-semibold uppercase tracking-wide text-slate-500 hover:text-slate-800"
            >
              History
              <StrokeIcon
                className={`h-3.5 w-3.5 transition-transform ${isHistoryOpen ? "" : "-rotate-90"}`}
              >
                <polyline points="6 9 12 15 18 9" />
              </StrokeIcon>
            </button>

            <ul hidden={!isHistoryOpen} className="flex-1 space-y-1 overflow-y-auto">
              {sessions.map((session) => {
                const isSelected = session.id === activeSessionId;
                if (confirming === session.id) {
                  return (
                    <li key={session.id} className="rounded-lg border border-red-200 bg-red-50 p-2.5">
                      <DeleteConfirmation
                        question="Delete this chat?"
                        confirmLabel="Confirm delete conversation"
                        onConfirm={() => {
                          setConfirming(null);
                          onDeleteSession(session.id);
                        }}
                        onCancel={() => setConfirming(null)}
                      />
                    </li>
                  );
                }
                return (
                  <li
                    key={session.id}
                    className={`group flex items-center gap-1 rounded-lg px-2 py-1.5 text-sm ${
                      isSelected
                        ? "bg-blue-50 text-blue-800"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => onSelectSession(session.id)}
                      className="min-w-0 flex-1 truncate text-left font-medium"
                    >
                      {session.topic ? (
                        <>
                          <span className="block truncate">{formatThemeLabel(session.topic)}</span>{" "}
                          <span className="block text-xs font-normal text-slate-500">
                            {session.title}
                          </span>
                        </>
                      ) : (
                        session.title
                      )}
                    </button>
                    <button
                      type="button"
                      aria-label={`Delete conversation ${session.title}`}
                      onClick={() => {
                        // An empty chat has nothing to lose, so there is nothing to confirm.
                        if (session.message_count === 0 && !session.topic) {
                          onDeleteSession(session.id);
                        } else {
                          setConfirming(session.id);
                        }
                      }}
                      className="rounded px-1.5 py-0.5 text-xs text-slate-400 transition hover:bg-red-50 hover:text-red-700 focus-visible:opacity-100 group-hover:opacity-100 [@media(hover:hover)]:opacity-0"
                    >
                      ×
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        <div className="mt-auto border-t border-slate-200 pt-3">
          <button
            type="button"
            onClick={() => onSelectSection("settings")}
            aria-current={activeSection === "settings" ? "page" : undefined}
            className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
              activeSection === "settings"
                ? "bg-blue-600 text-white"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
            }`}
          >
            <SettingsIcon />
            Settings
          </button>
        </div>
      </aside>
    </>
  );
}
