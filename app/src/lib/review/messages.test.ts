// Preneseno iz JS testova starog pregleda akorada (iste tvrdnje); `assert` je tanki omotač oko Vitest expect.
import { expect, test } from "vitest";
import type { Chord } from "../types";
import * as M from "./messages";
import * as T from "./timeline";

const GL = { ...T, ...M };
const assert = {
  ok: (v: unknown) => expect(v).toBeTruthy(),
  strictEqual: (a: unknown, b: unknown) => expect(a).toBe(b),
  deepStrictEqual: (a: unknown, b: unknown) => expect(a).toEqual(b),
  match: (a: string, r: RegExp) => expect(a).toMatch(r),
};
const mk = (...spec: [string, number, number][]): Chord[] =>
  spec.map(([c, s, e]) => ({ c, s, e, sec: 0, flag: false, confirmed: false }));
const shape = (ch: Chord[]) => ch.map((c) => [c.c, c.s, c.e]);
void mk; void shape; void GL;

test("check message: same chords, empty slots listed by line", () => {
  const m = GL.checkMessage({changes: [], empty: [3, 5, 9]});
  assert.strictEqual(m.kind, "ok");
  assert.match(m.text, /Akordi isti kao na traci/);
  assert.match(m.text, /nepopunjeno 3 mjesta za stih \(redovi 3, 5, 9\)/);
});

test("check message: changes listed with line numbers, long lists shortened", () => {
  const changes: M.ChartChange[] = [
    {op: "promijenjen", c: "Em", old: "G", line: 4},
    {op: "dodan", c: "F#m", old: null, line: 6},
    {op: "izbrisan", c: null, old: "A", line: 8},
  ];
  const m = GL.checkMessage({changes, empty: []});
  assert.strictEqual(m.kind, "warn");
  assert.strictEqual(m.text, "Na traci bi se promijenilo 3 akorda: red 4: G → Em · red 6: dodan F#m · red 8: izbrisan A");
  const many = GL.checkMessage({changes: Array(9).fill(changes[0]), empty: []});
  assert.match(many.text, /… i još 3$/);
});

test("check message: parse error names the line", () => {
  const m = GL.checkMessage({error: "red 2, kolona 4: nepoznat akord 'Fxx'", line: 2});
  assert.deepStrictEqual(m, {kind: "err", text: "red 2, kolona 4: nepoznat akord 'Fxx'", line: 2});
});

test("fill message: counts and leftover lines", () => {
  assert.strictEqual(GL.fillMessage({prepoznato: 25, popunjeno: 50, prazno: 6, visak: []}),
    "Prepoznato 25 postojećih stihova, upisano 50 novih, prazno ostalo 6 mjesta. Pregledaj pa Primijeni.");
  assert.strictEqual(GL.fillMessage({prepoznato: 1, popunjeno: 2, prazno: 0, visak: ["a", "b"]}),
    "Prepoznat 1 postojeći stih, upisana 2 nova. Bez mjesta su ostala 2 stiha (vidi ispod). Pregledaj pa Primijeni.");
  assert.strictEqual(GL.fillMessage({prepoznato: 0, popunjeno: 0, prazno: 3, visak: []}),
    "Nijedan novi stih nije upisan, prazno ostalo 3 mjesta.");
});

test("section message", () => {
  assert.strictEqual(GL.sectionMessage({naziv: "Solo · Nastavak 1", prazno: 0, visak: []}),
    "Prijedlog: „Solo · Nastavak 1“, stihovi su pomjereni. Pregledaj pa Primijeni.");
  assert.strictEqual(GL.sectionMessage({naziv: "Nastavak 2", prazno: 3, visak: ["a"]}),
    "Prijedlog: „Nastavak 2“, stihovi su pomjereni, prazno ostalo 3 mjesta. Bez mjesta je ostao 1 stih (vidi ispod). Pregledaj pa Primijeni.");
});

test("fill message mentions long lines that were split", () => {
  assert.strictEqual(GL.fillMessage({prepoznato: 0, popunjeno: 4, prazno: 0, visak: [], podijeljeno: 2}),
    "Upisana 4 nova. Redovi s više stihova podijeljeni na stihove: 2. Pregledaj pa Primijeni.");
});

test("transposeLabel matches the engine: sharps, H = B, slash bass", () => {
  assert.strictEqual(GL.transposeLabel("Dm", 2), "Em");
  assert.strictEqual(GL.transposeLabel("Bb", 2), "C");
  assert.strictEqual(GL.transposeLabel("Hm7", 1), "Cm7");
  assert.strictEqual(GL.transposeLabel("G/B", -2), "F/A");
  assert.strictEqual(GL.transposeLabel("C", -2), "A#");
  assert.strictEqual(GL.transposeLabel("X", 3), "X");
});

test("toneShiftLabel speaks in whole tones", () => {
  const want: Record<string, string> = {0: "original", 2: "+1 ton", "-2": "−1 ton", 1: "+½ tona", 3: "+1½ ton", 4: "+2 tona",
                "-5": "−2½ tona", 6: "+3 tona"};
  for (const [v, label] of Object.entries(want)) assert.strictEqual(GL.toneShiftLabel(+v), label);
});

test("textShift turns stored transpose into the text's offset from the recording", () => {
  assert.strictEqual(GL.textShift(-2), 2);   // Smak: tekst Em, snimak Dm
  assert.strictEqual(GL.textShift(10), 2);
  assert.strictEqual(GL.textShift(0), 0);
  assert.strictEqual(GL.textShift(6), 6);
  assert.strictEqual(GL.textShift(undefined), 0);
});

test("shiftOptions show the last chord of the song as an example", () => {
  const ch = [{c: "X"}, {c: "C"}, {c: "Dm"}, {c: "X"}];
  const opts = GL.shiftOptions(ch);
  assert.deepStrictEqual(opts.map(o => o.value), [-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6]);
  assert.strictEqual(opts.find(o => o.value === 2)!.text, "+1 ton (Dm → Em)");
  assert.strictEqual(opts.find(o => o.value === 0)!.text, "original (Dm)");
});
