export type Triple = [number, number, number]; // mandante, empate, visitante
export type ModelKey = "ensemble" | "poisson" | "lightgbm";

export interface Match {
  round: number;
  date: string;
  time: string | null;
  home: string;
  away: string;
  score: [number, number] | null;
  result: number | null; // índice em Triple
  probs: Record<ModelKey, Triple>;
  book: Triple | null;
  likely: [[number, number], [number, number], [number, number]];
}

export interface Season {
  code: string;
  label: string;
  trainedOn: number | null;
  matches: Match[];
}

export interface Dataset {
  generatedAt: string;
  teams: Record<string, string>;
  seasons: Season[];
}

export const MODELS: { key: ModelKey; label: string }[] = [
  { key: "ensemble", label: "Média" },
  { key: "poisson", label: "Poisson" },
  { key: "lightgbm", label: "LightGBM" },
];

export const pick = (p: Triple) => p.indexOf(Math.max(...p));

export interface Tally {
  played: number;
  model: number;
  bookPlayed: number;
  book: number;
}

export function tally(matches: Match[], model: ModelKey): Tally {
  const t: Tally = { played: 0, model: 0, bookPlayed: 0, book: 0 };
  for (const m of matches) {
    if (m.result === null) continue;
    t.played++;
    if (pick(m.probs[model]) === m.result) t.model++;
    if (m.book) {
      t.bookPlayed++;
      if (pick(m.book) === m.result) t.book++;
    }
  }
  return t;
}

export const roundsOf = (s: Season) => [...new Set(s.matches.map((m) => m.round))].sort((a, b) => a - b);

/** Primeira rodada com jogo ainda não disputado; se a temporada acabou, a última. */
export function defaultRound(s: Season): number {
  const next = s.matches.filter((m) => !m.score).sort((a, b) => a.date.localeCompare(b.date))[0];
  return next ? next.round : Math.max(...roundsOf(s));
}

export const pct = (x: number) => `${Math.round(x * 100)}%`;

export function formatDate(iso: string, opts: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC", ...opts }).format(new Date(`${iso}T12:00:00Z`));
}
