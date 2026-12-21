import type { SessionSummary } from "../api/sessions";

export type SidebarSection = "home" | "review" | "statistics";

const NAV_ITEMS: { id: SidebarSection; label: string }[] = [
  { id: "home", label: "Home" },
  { id: "review", label: "Review" },
  { id: "statistics", label: "Statistics" },
];

interface SidebarProps {
  activeSection: SidebarSection;
  sessions: SessionSummary[];
  activeSessionId: number | null;
  onSelectSection: (section: SidebarSection) => void;
  onNewSession: () => void;
  onSelectSession: (sessionId: number) => void;
  onDeleteSession: (sessionId: number) => void;
  onDeleteAllSessions: () => void;
}

export function Sidebar({
  activeSection,
  sessions,
  activeSessionId,
  onSelectSection,
  onNewSession,
  onSelectSession,
  onDeleteSession,
  onDeleteAllSessions,
}: SidebarProps) {
  return (
    <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white p-5">
      <div className="mb-6 flex items-center justify-between">
        <span className="inline-block rounded-md bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
          B2 First
        </span>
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
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onSelectSection(item.id)}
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

      {sessions.length > 0 && (
        <div className="mt-6 flex min-h-0 flex-1 flex-col border-t border-slate-200 pt-4">
          <div className="mb-2 flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
              History
            </span>
          </div>

          <ul className="flex-1 space-y-1 overflow-y-auto">
            {sessions.map((session) => {
              const isSelected = session.id === activeSessionId;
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
                    {session.title}
                  </button>
                  <button
                    type="button"
                    aria-label={`Delete conversation ${session.title}`}
                    onClick={() => onDeleteSession(session.id)}
                    className="rounded px-1.5 py-0.5 text-xs text-slate-400 transition hover:bg-red-50 hover:text-red-700"
                  >
                    ×
                  </button>
                </li>
              );
            })}
          </ul>

          <button
            type="button"
            onClick={onDeleteAllSessions}
            className="mt-3 w-full rounded-lg border border-slate-200 px-3 py-1.5 text-left text-xs font-medium text-slate-600 transition hover:border-red-200 hover:bg-red-50 hover:text-red-700"
          >
            Delete all chats
          </button>
        </div>
      )}
    </aside>
  );
}
