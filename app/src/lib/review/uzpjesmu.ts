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

/** Akord iznad riječi i novi početak na traci, kad akord tu počinje (nije nastavak spojenog) i riječ ima pravo vrijeme. */
export function startAt(line: TimedLine, word: number): { chord: number; s: number } | null {
  const c = line.chords.find((x) => x.word === word), w = line.words[word];
  return c && c.chord !== null && !c.cont && w && !w.est ? { chord: c.chord, s: w.s } : null;
}

/** Susjedna riječ u smjeru `dir`, ako iznad nje nema akorda (akord ne preskače drugi akord); inače null. */
export function neighborWord(line: TimedLine, word: number, dir: -1 | 1): number | null {
  const i = word + dir;
  return i >= 0 && i < line.words.length && chordAbove(line, i) === null ? i : null;
}

/** Akord `ci` smije na riječ `word`: druga, slobodna riječ, a redoslijed akorada u stihu ostaje isti. */
export function canMoveTo(line: TimedLine, ci: number, word: number): boolean {
  const c = line.chords[ci];
  if (!c || c.word === null || word === c.word || word < 0 || word >= line.words.length) return false;
  return line.chords.every((o, k) => k === ci || o.word === null || (k < ci ? o.word < word : o.word > word));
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
