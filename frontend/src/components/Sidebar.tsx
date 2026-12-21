export type SidebarSection = "home" | "review" | "statistics";

const NAV_ITEMS: { id: SidebarSection; label: string }[] = [
  { id: "home", label: "Home" },
  { id: "review", label: "Review" },
  { id: "statistics", label: "Statistics" },
];

interface SidebarProps {
  activeSection: SidebarSection;
  onSelectSection: (section: SidebarSection) => void;
  onNewSession: () => void;
}

export function Sidebar({
  activeSection,
  onSelectSection,
  onNewSession,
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
    </aside>
  );
}
