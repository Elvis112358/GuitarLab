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

test("tap later than the current chord's end pushes following chords", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6], ["D", 6, 10]);
  assert.ok(GL.pushBoundary(ch, 1, 4.5));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 4.5], ["F#", 4.5, 4.6], ["E", 4.6, 6], ["D", 6, 10]]);
  assert.ok(GL.pushBoundary(ch, 2, 7));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 4.5], ["F#", 4.5, 7], ["E", 7, 7.1], ["D", 7.1, 10]]);
});

test("tap earlier than the previous chord's start pulls earlier chords back", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6], ["D", 6, 10]);
  assert.ok(GL.pushBoundary(ch, 2, 1.5));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 1.4], ["F#", 1.4, 1.5], ["E", 1.5, 6], ["D", 6, 10]]);
});

test("push that cannot fit returns false and changes nothing", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6]);
  const before = shape(ch);
  assert.strictEqual(GL.pushBoundary(ch, 1, 5.95), false);
  assert.strictEqual(GL.pushBoundary(ch, 0, 1), false);
  assert.deepStrictEqual(shape(ch), before);
});

test("strict setBoundary still refuses to cross neighbours", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4]);
  assert.strictEqual(GL.setBoundary(ch, 1, 4.5), false);
  assert.ok(GL.setBoundary(ch, 1, 2.5));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 2.5], ["F#", 2.5, 4]]);
});

test("text start later than the first chord creates an X head", () => {
  const ch = mk(["Bm", 0, 6], ["F#", 6, 8]);
  assert.ok(GL.setTextStart(ch, 4));
  assert.deepStrictEqual(shape(ch), [["X", 0, 4], ["Bm", 4, 6], ["F#", 6, 8]]);
  assert.strictEqual(ch[0].sec, -1);
  assert.ok(GL.setTextStart(ch, 3));
  assert.deepStrictEqual(shape(ch), [["X", 0, 3], ["Bm", 3, 6], ["F#", 6, 8]]);
  assert.ok(GL.setTextStart(ch, 0));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 6], ["F#", 6, 8]]);
});

test("text end earlier than the last chord creates an X tail", () => {
  const ch = mk(["Bm", 0, 6], ["F#", 6, 12]);
  assert.ok(GL.setTextEnd(ch, 9));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 6], ["F#", 6, 9], ["X", 9, 12]]);
  assert.ok(GL.setTextEnd(ch, 12));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 6], ["F#", 6, 12]]);
});

test("text start beyond the first chord's end is refused", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 8]);
  assert.strictEqual(GL.setTextStart(ch, 5), false);
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 2], ["F#", 2, 8]]);
});

test("tap start index follows playback, not an old selection", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6]);
  assert.strictEqual(GL.tapStartIndex(ch, 3.0), 2);
  assert.strictEqual(GL.tapStartIndex(ch, 0.5), 1);
});

test("confirmAll confirms every chord from the text, not the parts outside it", () => {
  const ch = mk(["X", 0, 1], ["Bm", 1, 2], ["F#", 2, 4]);
  ch[0].confirmed = false; ch[1].flag = true;
  assert.strictEqual(GL.confirmAll(ch), 2);
  assert.deepStrictEqual(ch.map(c => c.confirmed), [false, true, true]);
});

test("dragging an edge widens one chord and narrows its neighbour", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6]);
  assert.ok(GL.resizeEdge(ch, 1, "end", 4.5, false));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 2], ["F#", 2, 4.5], ["E", 4.5, 6]]);
  assert.ok(GL.resizeEdge(ch, 1, "start", 1.5, false));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 1.5], ["F#", 1.5, 4.5], ["E", 4.5, 6]]);
});

test("plain drag stops at the neighbour; shift-drag pushes it", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6], ["D", 6, 8]);
  assert.strictEqual(GL.resizeEdge(ch, 1, "end", 6.5, false), false);
  assert.ok(GL.resizeEdge(ch, 1, "end", 6.5, true));
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 2], ["F#", 2, 6.5], ["E", 6.5, 6.6], ["D", 6.6, 8]]);
});

test("song start and end edges do not move", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4]);
  assert.strictEqual(GL.resizeEdge(ch, 0, "start", 0.5, false), false);
  assert.strictEqual(GL.resizeEdge(ch, 1, "end", 3.5, true), false);
});

test("while playing, confirm targets the chord that is sounding, not the selected one", () => {
  const ch = mk(["X", 0, 1], ["Bm", 1, 2], ["F#", 2, 4]);
  assert.strictEqual(GL.confirmTarget(ch, true, 2.5, 1), 2);
  assert.strictEqual(GL.confirmTarget(ch, false, 2.5, 1), 1);    // pauza: izabrani
  assert.strictEqual(GL.confirmTarget(ch, true, 0.5, 2), -1);    // svira dio van teksta: ništa
  assert.strictEqual(GL.confirmTarget(ch, false, 0.5, -1), -1);  // ništa izabrano
});

test("deleting a chord gives its time to the previous one", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4], ["E", 4, 6]);
  assert.strictEqual(GL.deleteChord(ch, 1), 0);
  assert.deepStrictEqual(shape(ch), [["Bm", 0, 4], ["E", 4, 6]]);
});

test("deleting the first chord gives its time to the next one", () => {
  const ch = mk(["Bm", 0, 2], ["F#", 2, 4]);
  assert.strictEqual(GL.deleteChord(ch, 0), 0);
  assert.deepStrictEqual(shape(ch), [["F#", 0, 4]]);
});

test("equal neighbours in the same section merge after a delete", () => {
  const ch = mk(["D", 0, 2], ["Em", 2, 3], ["D", 3, 5], ["A", 5, 6]);
  ch[0].confirmed = true; ch[2].flag = true;
  assert.strictEqual(GL.deleteChord(ch, 1), 0);
  assert.deepStrictEqual(shape(ch), [["D", 0, 5], ["A", 5, 6]]);
  assert.strictEqual(ch[0].confirmed, false);   // spojeni je potvrđen samo ako su oba bila
  assert.strictEqual(ch[0].flag, true);
});

test("equal neighbours in different sections stay apart; the last chord cannot be deleted", () => {
  const ch = mk(["D", 0, 2], ["Em", 2, 3], ["D", 3, 5]);
  ch[2].sec = 1;
  GL.deleteChord(ch, 1);
  assert.deepStrictEqual(shape(ch), [["D", 0, 3], ["D", 3, 5]]);
  const one = mk(["D", 0, 2]);
  assert.strictEqual(GL.deleteChord(one, 0), -1);
  assert.strictEqual(one.length, 1);
});

test("section boundary: nearest chord start, counted without X", () => {
  const ch = mk(["X", 0, 1], ["D", 1, 3], ["A", 3, 5], ["Hm", 5, 7], ["X", 7, 9]);
  assert.strictEqual(GL.boundaryIndex(ch, 3.2), 1);   // A je 2. akord iz teksta (indeks 1)
  assert.strictEqual(GL.boundaryIndex(ch, 4.4), 2);
  assert.strictEqual(GL.boundaryIndex(ch, 0.2), 0);
});

test("instrumental by name matches the server rule", () => {
  assert.ok(GL.isInstrumental("Solo · Nastavak 1") && GL.isInstrumental("Intro") && GL.isInstrumental("međuigra"));
  assert.ok(!GL.isInstrumental("Strofa 1") && !GL.isInstrumental("Nastavak 1"));
});
