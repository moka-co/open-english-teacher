export default function App() {
  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="w-64 shrink-0 border-r border-slate-200 bg-white p-6">
        <div className="mb-6">
          <span className="inline-block rounded-md bg-blue-50 px-2.5 py-1 text-xs font-semibold text-blue-700">
            B2 First
          </span>
        </div>
        <nav aria-label="Primary" className="space-y-2">
          <div className="rounded-lg bg-blue-600 px-3 py-2 text-sm font-medium text-white">
            Practice
          </div>
          <div className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100">
            Progress
          </div>
          <div className="rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-100">
            Settings
          </div>
        </nav>
      </aside>

      <main className="flex-1 p-8">
        <header className="border-b border-slate-200 pb-6">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Open English Teacher
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Cambridge B2 First pronunciation practice
          </p>
        </header>

        <section className="mt-8 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-base font-medium text-slate-900">
            Ready to practice
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Select an activity from the sidebar to begin your speaking session.
          </p>
        </section>
      </main>
    </div>
  );
}
