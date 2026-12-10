// Tab koji teče: stavke (broj praga na žici u trenutku t) i oznake akorada za prozor [t0, t1).
// Akordi su stupci iz istog hvata kao dijagram, na svaku drugu dobu; ostali slojevi su note sloja (više nota u
// istom trenutku = više stavki).
import type { Chord, Layer, Note } from "../types";
import { shapeFor } from "./shapes";

export interface TabItem { t: number; str: number; text: string; dim?: boolean }
export interface TabLabel { t: number; text: string; flag: boolean }

export const ZOOMS = [4, 8, 16] as const;

function columns(c: Chord, beats: number[]): number[] {
  const inside = beats.filter((b) => b >= c.s - 1e-6 && b < c.e - 1e-6);
  return inside.length ? inside.filter((_, i) => i % 2 === 0) : [c.s];
}

export function tabItems(layer: Layer, src: { chords: Chord[]; notes: Note[]; beats: number[]; dimBelow?: number }, t0: number,
  t1: number): { items: TabItem[]; labels: TabLabel[] } {
  const inWin = (t: number) => t >= t0 && t < t1;
  const labels = src.chords.filter((c) => inWin(c.s)).map((c) => ({ t: c.s, text: c.c, flag: c.flag }));
  const items: TabItem[] = [];
  if (layer === "akordi") {
    for (const c of src.chords) {
      if (c.e <= t0 || c.s >= t1) continue;
      const shape = shapeFor(c.c);
      if (!shape) continue;
      for (const t of columns(c, src.beats).filter(inWin))
        shape.frets.forEach((f, str) => { if (f !== null) items.push({ t, str, text: String(f) }); });
    }
  } else {
    const below = src.dimBelow ?? 0;
    for (const n of src.notes) {
      if (!inWin(n.s)) continue;
      const item: TabItem = { t: n.s, str: n.str, text: String(n.fret) };
      if ((n.c ?? 1) < below) item.dim = true;
      items.push(item);
    }
  }
  return { items, labels };
}

/** Stranica stavki oko t: preračunava se samo kad se k = floor(t / win) promijeni (i unazad). */
export function tabPage(t: number, win: number): { t0: number; t1: number } {
  const k = Math.floor(t / win);
  return { t0: k * win - win, t1: k * win + 2 * win };
}
