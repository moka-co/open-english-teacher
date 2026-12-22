export type Difficulty = "easy" | "medium" | "hard";

export interface PracticeSelection {
  topic?: string;
  difficulty?: Difficulty;
}

export const DIFFICULTY_OPTIONS: readonly { value: Difficulty; label: string }[] = [
  { value: "easy", label: "Easy" },
  { value: "medium", label: "Medium" },
  { value: "hard", label: "Hard" },
];

export const DEFAULT_B2_THEMES: readonly string[] = [
  "travel and holidays",
  "work and jobs",
  "education and learning",
  "health and fitness",
  "food and cooking",
  "sport",
  "technology",
  "the environment",
  "media and entertainment",
  "shopping and money",
  "family and relationships",
  "home and city life",
  "science",
  "culture and the arts",
];

export function formatThemeLabel(theme: string): string {
  return theme ? theme[0].toUpperCase() + theme.slice(1) : theme;
}

export async function fetchPracticeOptions(): Promise<string[] | null> {
  try {
    const response = await fetch("/api/practice/options");
    if (!response.ok) {
      return null;
    }
    const data = (await response.json()) as { themes?: unknown };
    if (Array.isArray(data?.themes) && data.themes.length > 0) {
      const themes = data.themes.filter((item): item is string => typeof item === "string");
      return themes.length > 0 ? themes : null;
    }
  } catch {
    // Keep built-in B2 First themes when offline or in unit tests.
  }
  return null;
}
