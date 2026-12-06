// Hvatovi za dijagrame: otvoreni za česte akorde, inače barre E- ili A-oblik bliži nultom pragu.
export interface Shape {
  frets: (number | null)[]; // žice E A D G B e; null = ne svira
  base: number; // prvi prag u prikazu
  barre: number | null;
}

const NOTES: Record<string, number> = { C: 0, D: 2, E: 4, F: 5, G: 7, A: 9, B: 11 };
const OPEN_STRINGS = [4, 9, 2, 7, 11, 4];
const x = null;

const OPEN: Record<string, (number | null)[]> = {
  C: [x, 3, 2, 0, 1, 0], A: [x, 0, 2, 2, 2, 0], G: [3, 2, 0, 0, 0, 3], E: [0, 2, 2, 1, 0, 0], D: [x, x, 0, 2, 3, 2],
  Am: [x, 0, 2, 2, 1, 0], Em: [0, 2, 2, 0, 0, 0], Dm: [x, x, 0, 2, 3, 1],
  E7: [0, 2, 0, 1, 0, 0], A7: [x, 0, 2, 0, 2, 0], D7: [x, x, 0, 2, 1, 2], G7: [3, 2, 0, 0, 0, 1], B7: [x, 2, 1, 2, 0, 2],
  C7: [x, 3, 2, 3, 1, 0], Am7: [x, 0, 2, 0, 1, 0], Em7: [0, 2, 0, 0, 0, 0], Dm7: [x, x, 0, 2, 1, 1],
  Cmaj7: [x, 3, 2, 0, 0, 0], Fmaj7: [x, x, 3, 2, 1, 0], Amaj7: [x, 0, 2, 1, 2, 0], Dmaj7: [x, x, 0, 2, 2, 2], Gmaj7: [3, 2, 0, 0, 0, 2],
};

// Pomaci od praga barre za E-oblik (korijen na E žici) i A-oblik (korijen na A žici).
const E_SHAPE: Record<string, (number | null)[]> = {
  "": [0, 2, 2, 1, 0, 0], m: [0, 2, 2, 0, 0, 0], "7": [0, 2, 0, 1, 0, 0], m7: [0, 2, 0, 0, 0, 0], maj7: [0, x, 1, 1, 0, x],
};
const A_SHAPE: Record<string, (number | null)[]> = {
  "": [x, 0, 2, 2, 2, 0], m: [x, 0, 2, 2, 1, 0], "7": [x, 0, 2, 0, 2, 0], m7: [x, 0, 2, 0, 1, 0], maj7: [x, 0, 2, 1, 2, 0],
};

export function parseChord(label: string): { root: number; name: string; quality: string } | null {
  const m = /^([A-H])([#b]?)([^/]*)/.exec(label.trim());
  if (!m) return null;
  const letter = m[1] === "H" ? "B" : m[1];
  const root = (NOTES[letter] + (m[2] === "#" ? 1 : m[2] === "b" ? -1 : 0) + 12) % 12;
  return { root, name: letter + m[2], quality: m[3] };
}

function withBase(frets: (number | null)[], barre: number | null): Shape {
  const played = frets.filter((f): f is number => f !== null && f > 0);
  const max = Math.max(0, ...played);
  return { frets, base: max <= 5 ? 1 : Math.min(...played), barre };
}

export function shapeFor(label: string): Shape | null {
  const p = parseChord(label);
  if (!p || !(p.quality in E_SHAPE)) return null;
  const open = OPEN[p.name + p.quality];
  if (open) return withBase(open, null);
  const fe = (p.root - 4 + 12) % 12;
  const fa = (p.root - 9 + 12) % 12;
  const [f, offsets] = fe <= fa ? [fe, E_SHAPE[p.quality]] : [fa, A_SHAPE[p.quality]];
  return withBase(offsets.map((o) => (o === null ? null : o + f)), f > 0 ? f : null);
}

/** Za svaku žicu: da li svira korijen akorda (kvadrat na dijagramu). */
export function rootStrings(label: string): boolean[] {
  const p = parseChord(label);
  const s = shapeFor(label);
  if (!p || !s) return [];
  return s.frets.map((f, i) => f !== null && (OPEN_STRINGS[i] + f) % 12 === p.root);
}
