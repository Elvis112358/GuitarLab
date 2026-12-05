// Veza akorda na traci i akorda u tekstu: i-ti akord dijela dobija i-ti akord teksta tog dijela.
import type { ChartLine, PlayerData } from "../types";

export interface TokenRef {
  line: [sec: number, line: number];
  k: number;
}

/** Ključ je indeks u `data.chords`. */
export function tokenMap(data: PlayerData): Map<number, TokenRef> {
  const out = new Map<number, TokenRef>();
  const tokens = (data.lines ?? []).map((sec, si) =>
    sec.lines.flatMap((l, li) => l.chords.map((_, k) => ({ line: [si, li] as [number, number], k }))));
  const used = new Map<number, number>();
  data.chords.forEach((c, i) => {
    if (c.c === "X" || c.sec < 0 || c.sec >= tokens.length) return;
    const n = used.get(c.sec) ?? 0;
    const tok = tokens[c.sec][n];
    if (!tok) return;
    used.set(c.sec, n + 1);
    out.set(i, tok);
  });
  return out;
}

export function activeToken(data: PlayerData, map: Map<number, TokenRef>, t: number): TokenRef | null {
  const i = data.chords.findIndex((c) => c.s <= t && t < c.e);
  return i < 0 ? null : map.get(i) ?? null;
}

export interface Segment {
  k: number | null; // redni broj akorda u stihu, null = tekst prije prvog akorda
  chord: string;
  text: string;
}

/** Stih podijeljen na komade: akord iznad teksta koji počinje u njegovoj koloni. */
export function segments(line: ChartLine): Segment[] {
  const out: Segment[] = [];
  const lyric = line.lyric ?? "";
  const first = line.chords[0]?.[0] ?? lyric.length;
  if (first > 0 && lyric.slice(0, first)) out.push({ k: null, chord: "", text: lyric.slice(0, first) });
  line.chords.forEach(([col, chord], k) => {
    const end = line.chords[k + 1]?.[0] ?? lyric.length;
    out.push({ k, chord, text: lyric.slice(col, Math.max(col, end)) });
  });
  return out;
}
