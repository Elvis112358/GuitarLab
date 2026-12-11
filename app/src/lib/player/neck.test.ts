import { expect, test } from "vitest";
import { chordHint, chordTones, neckAria, neckFrets, neckMarks, noteHint, noteName, noteWindow } from "./neck";

const note = (s: number, e: number, gp: number, str: number, fret: number) => ({ s, e, p: gp, gp, str, fret });

test("chordTones", () => {
  expect(chordTones("Bm")).toEqual({ root: 11, tones: [11, 2, 6] });
  expect(chordTones("E7")?.tones).toEqual([4, 8, 11, 2]);
  expect(chordTones("H")?.root).toBe(11);
  expect(chordTones("Bb")?.root).toBe(10);
  expect(chordTones("D/F#")?.tones).toEqual([2, 6, 9]);
  expect(chordTones("Asus4")?.tones).toEqual([9, 1, 4]); // nepoznata vrsta → dur
  expect(chordTones("Bdim")?.tones).toEqual([11, 3, 6]); // nepoznata vrsta koja ne počinje s „m“ → dur trozvuk
  expect(chordTones("Cmaj7")?.tones).toEqual([0, 4, 7, 11]);
  expect(chordTones("Am7")?.tones).toEqual([9, 0, 4, 7]);
  for (const l of ["N", "X", "", "zz"]) expect(chordTones(l)).toBeNull();
});

test("neckMarks: Bm barre, korijen na A žici, obrisi D i F#", () => {
  const m = neckMarks("Bm");
  expect(m.filter((x) => x.kind === "hvat").map((x) => [x.str, x.fret])).toEqual([[1, 2], [2, 4], [3, 4], [4, 3], [5, 2]]);
  expect(m.find((x) => x.kind === "x")).toEqual({ str: 0, fret: 0, kind: "x", root: false });
  expect(m.find((x) => x.str === 1 && x.fret === 2)?.root).toBe(true);
  expect(m.some((x) => x.kind === "obris" && x.str === 0 && x.fret === 7)).toBe(true); // B na E žici
  expect(m.filter((x) => x.str === 1 && x.fret === 2)).toHaveLength(1); // pozicija hvata nije i obris
  expect(m.every((x) => x.fret <= 15)).toBe(true);
});

test("neckMarks: bez hvata samo obrisi, N prazno", () => {
  const m = neckMarks("Bdim");
  expect(m.length).toBeGreaterThan(0);
  expect(m.every((x) => x.kind === "obris")).toBe(true);
  expect(m.some((x) => x.root)).toBe(true);
  expect(neckMarks("N")).toEqual([]);
  expect(neckMarks("X")).toEqual([]);
});

test("noteWindow: sada i sljedeće dvije, pauza", () => {
  const n = [note(0, 1, 60, 2, 10), note(1.5, 2, 62, 3, 7), note(3, 4, 64, 3, 9), note(5, 6, 65, 4, 6)];
  expect(noteWindow(n, 0.5)).toEqual({ now: [n[0]], next: [n[1], n[2]] });
  expect(noteWindow(n, 1.2)).toEqual({ now: [], next: [n[1], n[2]] });
  expect(noteWindow(n, 9)).toEqual({ now: [], next: [] });
});

test("noteWindow: dvije note istovremeno (polifonija), poredane po visini", () => {
  const n = [note(0, 2, 64, 4, 5), note(0.5, 1.5, 59, 3, 4)];
  expect(noteWindow(n, 1).now).toEqual([n[1], n[0]]);
});

test("opisi", () => {
  expect(noteName(66)).toBe("F#");
  expect(noteName(59)).toBe("B");
  expect(chordHint("Bm")).toBe("barre na 2. pragu");
  expect(chordHint("Am")).toBe("otvoreni hvat");
  expect(chordHint("Bdim")).toBe("");
  expect(noteHint(note(0, 1, 66, 4, 7))).toBe("B žica, 7. prag");
  expect(noteHint(note(0, 1, 40, 0, 0))).toBe("prazna E žica");
  expect(neckAria("akordi", "Bm", { now: [], next: [] })).toBe("Vrat gitare, akordi: hvat Bm, barre na 2. pragu, ostali tonovi B, D i F# označeni obrisom");
  expect(neckAria("akordi", null, { now: [], next: [] })).toBe("Vrat gitare, akordi: nema akorda");
  expect(neckAria("vokal", null, { now: [note(0, 1, 66, 4, 7)], next: [note(1, 2, 69, 4, 10)] }))
    .toBe("Vrat gitare, vokal: sada F# na 7. pragu B žice, slijedi A");
  expect(neckAria("vokal", null, { now: [note(0, 1, 59, 3, 4), note(0, 1, 64, 4, 5)], next: [] }))
    .toBe("Vrat gitare, vokal: sada B na 4. pragu G žice i E na 5. pragu B žice");
  expect(neckAria("bas", null, { now: [], next: [note(1, 2, 69, 4, 10), note(2, 3, 61, 4, 2)] }))
    .toBe("Vrat gitare, bas: pauza, slijede A i C#");
  expect(neckAria("bas", null, { now: [], next: [] })).toBe("Vrat gitare, bas: nema tona");
});

test("neckFrets: najmanje 15 pragova, a više kad analiza ima visoke note (engine ide do 17.)", () => {
  expect(neckFrets([[], []])).toBe(15);
  expect(neckFrets([[note(0, 1, 64, 5, 12)], [note(0, 1, 40, 0, 3)]])).toBe(15);
  expect(neckFrets([[note(0, 1, 81, 5, 17)], []])).toBe(17);
  expect(neckFrets([[], [note(0, 1, 80, 5, 16)]])).toBe(16);
});


test("neckFrets i opis za Lead gitaru (do 22. praga)", () => {
  expect(neckFrets([[], [note(0, 1, 86, 5, 22)], []])).toBe(22);
  expect(neckAria("lead", null, { now: [], next: [] })).toBe("Vrat gitare, lead gitara: nema tona");
  expect(neckAria("gp", null, { now: [], next: [] })).toBe("Vrat gitare, GP referenca: nema tona");
});
