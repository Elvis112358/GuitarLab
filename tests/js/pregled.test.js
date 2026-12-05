// Logika granica stranice za pregled (tools/pregled.js); pokreće je tests/test_pregled_js.py.
const test = require("node:test");
const assert = require("node:assert");
const GL = require("../../tools/pregled.js");

const mk = (...spec) => spec.map(([c, s, e]) => ({c, s, e, sec: 0, flag: false, confirmed: false}));
const shape = ch => ch.map(c => [c.c, c.s, c.e]);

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

test("check message: same chords, empty slots listed by line", () => {
  const m = GL.checkMessage({changes: [], empty: [3, 5, 9]});
  assert.strictEqual(m.kind, "ok");
  assert.match(m.text, /Akordi isti kao na traci/);
  assert.match(m.text, /nepopunjeno 3 mjesta za stih \(redovi 3, 5, 9\)/);
});

test("check message: changes listed with line numbers, long lists shortened", () => {
  const changes = [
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
  const want = {0: "original", 2: "+1 ton", "-2": "−1 ton", 1: "+½ tona", 3: "+1½ ton", 4: "+2 tona",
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
  assert.strictEqual(opts.find(o => o.value === 2).text, "+1 ton (Dm → Em)");
  assert.strictEqual(opts.find(o => o.value === 0).text, "original (Dm)");
});
