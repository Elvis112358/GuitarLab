// Vrat gitare bez prikaza: tonovi akorda, oznake na vratu, note koje zvuče i sljedeće, opisi.
// Žica 0 = niska E (isto kao Shape.frets i analysis.json). Pozicije nota dolaze iz analize, ovdje se ne računaju.
import type { Layer, Note } from "../types";
import { parseChord, shapeFor } from "./shapes";

const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const OPEN = [4, 9, 2, 7, 11, 4]; // E A D G B e
const STRINGS = ["E", "A", "D", "G", "B", "e"];
const QUALITIES: Record<string, number[]> = {
  "": [0, 4, 7], m: [0, 3, 7], "7": [0, 4, 7, 10], m7: [0, 3, 7, 10], maj7: [0, 4, 7, 11],
};

export interface Mark { str: number; fret: number; kind: "hvat" | "obris" | "x"; root: boolean }
export interface NoteWin { now: Note[]; next: Note[] }

export const noteName = (p: number): string => NAMES[((p % 12) + 12) % 12];

/** Koliko pragova crtati: 15 kao na platnu, a više ako analiza stavi note iznad (Vokal i Bas do 17., Lead do 22.). */
export function neckFrets(layers: Note[][], min = 15): number {
  let max = min;
  for (const ns of layers) for (const n of ns) if (n.fret > max) max = n.fret;
  return max;
}

export function chordTones(label: string): { root: number; tones: number[] } | null {
  const c = parseChord(label);
  if (!c) return null;
  const q = c.quality.split("/")[0];
  const iv = QUALITIES[q] ?? (q.startsWith("m") && !q.startsWith("maj") ? QUALITIES.m : QUALITIES[""]);
  return { root: c.root, tones: iv.map((i) => (c.root + i) % 12) };
}

export function neckMarks(label: string, maxFret = 15): Mark[] {
  const ct = chordTones(label);
  if (!ct) return [];
  const shape = shapeFor(label);
  const out: Mark[] = [];
  const held = new Set<string>();
  shape?.frets.forEach((f, s) => {
    if (f === null) { out.push({ str: s, fret: 0, kind: "x", root: false }); return; }
    held.add(`${s}:${f}`);
    out.push({ str: s, fret: f, kind: "hvat", root: (OPEN[s] + f) % 12 === ct.root });
  });
  for (let s = 0; s < 6; s++)
    for (let f = 0; f <= maxFret; f++) {
      const pc = (OPEN[s] + f) % 12;
      if (!held.has(`${s}:${f}`) && ct.tones.includes(pc)) out.push({ str: s, fret: f, kind: "obris", root: pc === ct.root });
    }
  return out;
}

export function noteWindow(notes: Note[], t: number, n = 2): NoteWin {
  const now = notes.filter((x) => x.s <= t && t < x.e).sort((a, b) => a.gp - b.gp);
  const next: Note[] = [];
  for (const x of notes) {
    if (x.s > t) next.push(x);
    if (next.length === n) break;
  }
  return { now, next };
}

export function chordHint(label: string): string {
  const s = shapeFor(label);
  if (!s) return "";
  return s.barre !== null ? `barre na ${s.barre}. pragu` : "otvoreni hvat";
}

export const noteHint = (n: Note): string =>
  n.fret === 0 ? `prazna ${STRINGS[n.str]} žica` : `${STRINGS[n.str]} žica, ${n.fret}. prag`;

/** „A“, „A i B“, „A, B i C“ */
function list(xs: string[]): string {
  return xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} i ${xs[xs.length - 1]}`;
}

const LAYER_WORD: Record<Layer, string> = { akordi: "akordi", vokal: "vokal", lead: "lead gitara", ritam: "ritam gitara", bas: "bas",
  gp: "GP referenca" };

export function neckAria(layer: Layer, chord: string | null, win: NoteWin): string {
  const head = `Vrat gitare, ${LAYER_WORD[layer]}: `;
  if (layer === "akordi") {
    const ct = chord ? chordTones(chord) : null;
    if (!chord || !ct) return head + "nema akorda";
    const hint = chordHint(chord);
    const tones = list(ct.tones.map(noteName));
    return head + (hint ? `hvat ${chord}, ${hint}, ` : `${chord}, `) + `ostali tonovi ${tones} označeni obrisom`;
  }
  const at = (x: Note) => (x.fret === 0 ? `${noteName(x.gp)} na praznoj ${STRINGS[x.str]} žici`
    : `${noteName(x.gp)} na ${x.fret}. pragu ${STRINGS[x.str]} žice`);
  const next = win.next.length ? `slijed${win.next.length > 1 ? "e" : "i"} ${list(win.next.map((x) => noteName(x.gp)))}` : "";
  if (win.now.length) return head + `sada ${list(win.now.map(at))}` + (next ? `, ${next}` : "");
  return head + (next ? `pauza, ${next}` : "nema tona");
}
