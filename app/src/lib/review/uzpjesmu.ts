// Pogled „Uz pjesmu“ u editoru (plan 2A): prijedlozi oznake, susjedna riječ, početak riječi ±0,05 s.
import type { TimedLine } from "../player/lyrics";

const ROOT = /^([A-H][#b]?)/;

/** Oznaka, pa korijen kao dur, mol i 7 (bez ponavljanja): „E7“ → E7, E, Em. */
export function chordOptions(label: string): string[] {
  const m = ROOT.exec(label);
  if (!m) return [];
  const r = m[1];
  return [...new Set([label, r, `${r}m`, `${r}7`])].slice(0, 3);
}

/** Indeks u `line.chords` akorda iznad riječi, inače null. */
export function chordAbove(line: TimedLine, word: number): number | null {
  const k = line.chords.findIndex((c) => c.word === word);
  return k < 0 ? null : k;
}

/** Prva riječ u smjeru `dir` iznad koje nema akorda; null na kraju stiha. */
export function neighborWord(line: TimedLine, word: number, dir: -1 | 1): number | null {
  for (let i = word + dir; i >= 0 && i < line.words.length; i += dir) if (chordAbove(line, i) === null) return i;
  return null;
}

/** Novi početak riječi (kraj ostaje); null kad bi prešao početak prethodne riječi, kraj svoje ili nulu. */
export function nudgeStart(line: TimedLine, word: number, dir: -1 | 1, step = 0.05): { s: number; e: number } | null {
  const w = line.words[word];
  if (!w) return null;
  const s = Math.round((w.s + dir * step) * 1000) / 1000;
  const prev = line.words[word - 1];
  if (s < 0 || s >= w.e || (prev && s < prev.s)) return null;
  return { s, e: w.e };
}
