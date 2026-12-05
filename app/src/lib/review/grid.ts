// Mreža doba (beat_grid) i dijelovi na traci pregleda, kao u starom pregledu akorada (server po pjesmi).
import type { ChartSection, Chord } from "../types";

export function beatLen(g: number[], t: number): number {
  if (g.length < 2) return 0.5;
  let i = g.findIndex((b) => b > t);
  if (i <= 0) i = 1;
  if (i >= g.length) i = g.length - 1;
  return g[i] - g[i - 1];
}

export function nearestBeat(g: number[], t: number): number {
  let best: number | null = null;
  for (const b of g) if (best === null || Math.abs(b - t) < Math.abs(best - t)) best = b;
  return best ?? t;
}

/** Na najbliži udarac ako je unutar četvrtine dobe. */
export function snapped(g: number[], t: number): number {
  const b = nearestBeat(g, t);
  return Math.abs(b - t) <= beatLen(g, t) / 4 ? b : t;
}

/** Novi početak akorda za strelicu: susjedna doba, ili četvrtina dobe (Shift). */
export function arrowTarget(g: number[], s: number, dir: 1 | -1, fine: boolean): number {
  if (fine) return s + (dir * beatLen(g, s)) / 4;
  const b = nearestBeat(g, s), k = g.indexOf(b);
  if (Math.abs(b - s) > 1e-3) return dir > 0 ? g.find((x) => x > s) ?? s : [...g].reverse().find((x) => x < s) ?? s;
  return g[k + dir] ?? s;
}

export function regrid(g: number[], factor: 2 | 0.5): number[] {
  if (factor === 0.5) return g.filter((_, i) => i % 2 === 0);
  const out: number[] = [];
  g.forEach((b, i) => {
    out.push(b);
    if (i + 1 < g.length) out.push(+((b + g[i + 1]) / 2).toFixed(3));
  });
  return out;
}

export interface TimedSection { sec: number; name: string; s: number; e: number }

/** Dijelovi se izvode iz akorada (sec = indeks dijela u tekstu). */
export function chordSections(chords: Chord[], lines: ChartSection[]): TimedSection[] {
  const out: TimedSection[] = [];
  for (const c of chords) {
    if (c.sec === undefined || c.sec < 0) continue;
    const last = out[out.length - 1];
    if (last && last.sec === c.sec) last.e = c.e;
    else out.push({ sec: c.sec, name: lines[c.sec]?.name ?? "", s: c.s, e: c.e });
  }
  return out;
}
