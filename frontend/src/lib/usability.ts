/** Usability metrics, computed from rows (same formulas as eval/usability/summarize.py). Nothing here is hardcoded. */
export interface UsabilityRow {
  participant: string; age: string; complaint: string; language: string; completed: string; time_s: string; taps: string;
  typed_words: string; speech_errors: string; understood_consent: string; understood_safety: string;
  independent_completion: string; data_type: string; notes: string;
}
export interface UsabilitySet { label: string; source: string | null; rows: UsabilityRow[] }
export interface UsabilityData { synthetic: UsabilitySet; real: UsabilitySet | null }

const YES = new Set(["yes", "y", "true", "1"]);
export const isYes = (v: string) => YES.has((v || "").trim().toLowerCase());
const num = (v: string) => Number(v || 0);
const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : NaN);
const median = (xs: number[]) => {
  if (!xs.length) return NaN;
  const s = [...xs].sort((a, b) => a - b); const m = Math.floor(s.length / 2);
  return s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2;
};

export function usabilityMetrics(rows: UsabilityRow[]) {
  const n = rows.length;
  const ok = rows.filter((r) => isYes(r.completed));
  const pct = (f: (r: UsabilityRow) => boolean) => (n ? (100 * rows.filter(f).length) / n : NaN);
  return {
    participants: n, completed: ok.length, completionRate: pct((r) => isYes(r.completed)),
    avgSuccessTime: mean(ok.map((r) => num(r.time_s))), medianSuccessTime: median(ok.map((r) => num(r.time_s))),
    avgTaps: mean(rows.map((r) => num(r.taps))), avgSpeechErrors: mean(rows.map((r) => num(r.speech_errors))),
    typedWords: rows.reduce((a, r) => a + num(r.typed_words), 0), zeroTypingRate: pct((r) => num(r.typed_words) === 0),
    consent: pct((r) => isYes(r.understood_consent)), safety: pct((r) => isYes(r.understood_safety)),
    independent: pct((r) => isYes(r.independent_completion)),
    notCompleted: rows.filter((r) => !isYes(r.completed)).map((r) => r.participant),
  };
}
export type UsabilityMetrics = ReturnType<typeof usabilityMetrics>;
