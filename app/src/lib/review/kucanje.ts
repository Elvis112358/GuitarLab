// Kucaj uz pjesmu (plan 2B, spec 2026-12-09 tačka 5b): razmaknica = sljedeći akord (ili stih) počinje sada.
import type { Chord } from "../types";
import type { TimedLine } from "../player/lyrics";
import { pushBoundary } from "./timeline";
import { canMoveTo } from "./uzpjesmu";

export const TAP_LATENCY = 0.05; // s, prosječno kašnjenje pritiska (isto kao kucanje u pogledu Precizno)

/** Najbliža doba (ili pola dobe kad je `half`) iz beat_grid; bez privlačenja vrijeme ostaje. */
export function snapTap(grid: number[], t: number, half: boolean, on: boolean): number {
  if (!on || !grid.length) return t;
  let best = grid[0];
  const consider = (x: number) => { if (Math.abs(x - t) < Math.abs(best - t)) best = x; };
  grid.forEach((b, i) => {
    consider(b);
    if (half && i + 1 < grid.length) consider((b + grid[i + 1]) / 2);
  });
  return Math.round(best * 1000) / 1000;
}

/** Akordi pjesme za tipke 1–7: redom prvog javljanja, bez X (van teksta) i N. */
export function palette(chords: Chord[]): string[] {
  const out: string[] = [];
  for (const c of chords) if (c.c !== "X" && c.c !== "N" && !out.includes(c.c)) out.push(c.c);
  return out.slice(0, 7);
}

/** Udarac: akord k počinje u t (susjedi se guraju kao u Precizno) i potvrđen je, jer ga je čovjek čuo. */
export function tapChord(chords: Chord[], k: number, t: number): boolean {
  if (!pushBoundary(chords, k, t)) return false;
  chords[k].confirmed = true;
  return true;
}

export type Snap = { s: number; e: number; confirmed: boolean }[];
export const snapshot = (chords: Chord[]): Snap => chords.map(({ s, e, confirmed }) => ({ s, e, confirmed }));
export function restore(chords: Chord[], snap: Snap): void {
  snap.forEach((x, i) => { if (chords[i]) Object.assign(chords[i], x); });
}

/** Indeks (u data.chords) prvog akorda koji počinje u stihu; nastavak spojenog akorda se ne broji. */
export function firstChordOfLine(line: TimedLine): number | null {
  return line.chords.find((c) => c.chord !== null && !c.cont)?.chord ?? null;
}

/** Riječ koja se pjeva u t (prva s pravim vremenom koja još nije završila), kao pravilo faze 11 A. */
export function wordAtTime(line: TimedLine, t: number): number | null {
  const k = line.words.findIndex((w) => !w.est && t < w.e);
  return k < 0 ? null : k;
}

/** Prvi stih s tekstom od indeksa `from` (taktovi instrumentala se preskaču). */
export function nextLyricLine(lines: TimedLine[], from: number): number | null {
  for (let i = Math.max(0, from); i < lines.length; i++) if (!lines[i].bars) return i;
  return null;
}

/** Gdje kucnuti akord `chord` (počinje u t) ide u tekstu: iznad riječi koja se tada pjeva, samo u svom stihu
 *  i samo na slobodnu riječ između susjednih akorada (kao strelice u pogledu Uz pjesmu); null kad ostaje. */
export function moveFor(lines: TimedLine[], chord: number, t: number):
  { li: number; ci: number; word: number; sec: number; line: number } | null {
  const li = lines.findIndex((l) => !l.bars && l.chords.some((c) => c.chord === chord && !c.cont));
  if (li < 0) return null;
  const l = lines[li], ci = l.chords.findIndex((c) => c.chord === chord && !c.cont);
  const word = wordAtTime(l, t);
  if (word === null || word === l.chords[ci].word || !canMoveTo(l, ci, word)) return null;
  return { li, ci, word, sec: l.sec, line: l.li };
}

/** „1 stih“, „2 stiha“, „5 stihova“ (bosanski: 1, 21… / 2–4, 22–24… / ostalo). */
export function count(n: number, one: string, few: string, many: string): string {
  const d = n % 10, h = n % 100;
  return `${n} ${d === 1 && h !== 11 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many}`;
}

/** Zašto akord k ne može dobiti oznaku iz palete (null kad može). Ista oznaka kao susjedni akord bi u akordi.txt
 *  spojila dva akorda u jedan (isti uzastopni akordi su jedan akord), pa bi se kucanje i poništavanje pomjerili. */
export function paletteBlocked(chords: Chord[], k: number, label: string | undefined): string | null {
  const c = chords[k];
  if (!c) return "Kucanje je stiglo do kraja pjesme: Završi kucanje.";
  if (!label) return "Paleta ima samo prikazane akorde: taj broj nije u njoj.";
  if (c.c === "X") return "Ovdje je dio van teksta: oznaka se ne mijenja. Razmaknica za kucanje.";
  if (label === c.c) return null;
  if (chords[k - 1]?.c === label || chords[k + 1]?.c === label)
    return `${label} bi se spojio sa susjednim ${label}: kucaj razmaknicom, a oznaku ispravi u pogledu Uz pjesmu.`;
  return null;
}

/** Dopuna poruke kad je udarac na početak stiha obrisao vremena kasnijih stihova (n iz rute rijeci/stih). */
export function lineCleared(n: number): string {
  if (n <= 0) return "";
  return ` ${n === 1 ? "Kasniji stih koji je počinjao" : "Kasniji stihovi koji su počinjali"} prije ovog udarca ${
    n === 1 ? "čeka svoj udarac" : "čekaju svoj udarac"} (${count(n, "stih", "stiha", "stihova")}).`;
}
