import type { Chord } from "../types";

/** Akordi koji se sviraju: bez X (van teksta) i N (bez akorda); susjedni isti spojeni u jedan. */
export function playable(chords: Chord[]): Chord[] {
  const out: Chord[] = [];
  for (const c of chords) {
    if (c.c === "X" || c.c === "N") continue;
    const last = out[out.length - 1];
    if (last && last.c === c.c && Math.abs(last.e - c.s) < 1e-6) out[out.length - 1] = { ...last, e: c.e, flag: last.flag || c.flag };
    else out.push({ ...c });
  }
  return out;
}

export interface NowNext {
  now: Chord | null;
  left: number;
  next: { chord: Chord; in: number }[];
}

export function nowAndNext(chords: Chord[], t: number, n = 3): NowNext {
  let i = chords.findIndex((c) => c.e > t);
  if (i < 0) return { now: null, left: 0, next: [] };
  const playing = chords[i].s <= t;
  const now = playing ? chords[i] : null;
  if (playing) i += 1;
  return {
    now,
    left: now ? now.e - t : 0,
    next: chords.slice(i, i + n).map((chord) => ({ chord, in: chord.s - t })),
  };
}
