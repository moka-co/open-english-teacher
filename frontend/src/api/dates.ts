/** Describe a moment in the student's own time zone, e.g. "tomorrow at 09:00". */
export function formatWhen(iso: string, now: Date = new Date()): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  const time = date.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });
  const tomorrow = new Date(now);
  tomorrow.setDate(now.getDate() + 1);
  let day = date
    .toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" })
    .replace(",", "");
  if (date.toDateString() === now.toDateString()) {
    day = "today";
  } else if (date.toDateString() === tomorrow.toDateString()) {
    day = "tomorrow";
  }
  return `${day} at ${time}`;
}
