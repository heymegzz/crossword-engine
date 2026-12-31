export type Edition = { id: string; date: string; kind: string };
export type Catalog = { puzzles: Edition[]; repo: string; kind: string };
export type Entry = {
  id: string;
  row: number;
  col: number;
  size: number;
  direction: string;
  clue: string;
  topic: string;
};
export type Board = {
  id: string;
  date: string;
  mask: string[];
  entries: Entry[];
};
export type Solution = {
  grid: string[];
  words: { id: string; source: { title: string; url: string } }[];
};
export type Play = {
  persona: string;
  words_solved: number;
  gave_up: boolean;
  attempts: { word: string; guess: string }[];
};
export type Replay = {
  record: Play;
  events: { correct: boolean; streak: number; support: number }[];
};
export type Round = {
  round: number;
  news_date: string;
  scores: Record<string, number>;
  selected: number;
  initial_choice: number;
  metrics: Metrics;
  changes: {
    feature: string;
    hits: number;
    misses: number;
    before: number;
    after: number;
  }[];
};
type Metrics = {
  distance: number;
  hit_rate: number;
  give_up_rate: number;
  worst: number;
  accuracy: number;
};
type Arm = { plays: Play[]; metrics: Metrics };
export type Results = {
  kind: string;
  summary: { baseline: Metrics; adaptive: Metrics };
  results: { news_date: string; baseline: Arm; adaptive: Arm }[];
};

export async function get<T>(key: string): Promise<T> {
  const response = await fetch("data/" + key + ".json", {
    signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) throw Error("Unavailable edition");
  return response.json();
}
export function one<T extends Element = HTMLElement>(
  selector: string,
  scope: ParentNode = document,
): T {
  const found = scope.querySelector<T>(selector);
  if (!found) throw Error("Missing " + selector);
  return found;
}
export function escapeText(s: string) {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}
export function day(d: string) {
  return new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}
export const pct = (n: number) => Math.round(n * 100) + "%";
export const persona = (name: string) =>
  name.startsWith("sports")
    ? "Sports"
    : name.startsWith("entertainment")
      ? "Entertainment"
      : "Current affairs";
export function failure(parent: HTMLElement, retry: () => void) {
  parent.innerHTML =
    '<p role="alert">Couldn’t load this edition. Check your connection.</p><button>Try again</button>';
  one("button", parent).onclick = retry;
}
