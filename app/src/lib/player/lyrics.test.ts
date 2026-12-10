import { describe, expect, it } from "vitest";
import type { Chord, PlayerData } from "../types";
import { tokenMap } from "./lyrics";

const ch = (c: string, s: number, e: number, sec: number): Chord => ({ c, s, e, sec, flag: false, confirmed: true });

function data(chords: Chord[]): PlayerData {
  return {
    id: "x", title: "", artist: "", key: null, tempo: null, transpose: 0, chords, sections: [], audio: "", stems: [],
    guitar_model: null, chords_source: "ground_truth", akordi: "potvrdjeno", notes: [], lead: [], ritam: [], bass: [], beats: [],
    analiza: false, nesigurno: { vokal: 0, lead: 0 },
    lines: [
      { name: "Strofa", lines: [{ chords: [[0, "Am"], [6, "C"]], lyric: "Ja te volim" }, { chords: [[0, "G"]], lyric: "jako" }] },
      { name: "Refren", lines: [{ chords: [[0, "F"], [3, "E"]], lyric: "" }] },
    ],
  };
}

describe("tekst uz akorde", () => {
  it("akordi dobijaju tokene svog dijela redom; X se preskače", () => {
    const d = data([ch("X", 0, 1, -1), ch("Am", 1, 2, 0), ch("C", 2, 3, 0), ch("G", 3, 4, 0), ch("F", 4, 5, 1), ch("E", 5, 6, 1)]);
    const m = tokenMap(d);
    expect(m.get(1)).toEqual([{ line: [0, 0], k: 0 }]);
    expect(m.get(3)).toEqual([{ line: [0, 1], k: 0 }]);
    expect(m.get(5)).toEqual([{ line: [1, 0], k: 1 }]);
    expect(m.has(0)).toBe(false);
  });

  it("isti uzastopni akordi su jedan akord na traci (kao _merge): preko redova i dijelova", () => {
    const d = data([ch("Bm", 0, 1, 0), ch("F#", 1, 3, 0), ch("Bm", 3, 5, 0), ch("A", 5, 6, 1)]);
    d.lines = [
      { name: "S", lines: [{ chords: [[0, "Bm"], [8, "F#"]], lyric: "ja te volim" }, { chords: [[0, "F#"], [8, "Bm"]], lyric: "ti me ne" }] },
      { name: "R", lines: [{ chords: [[0, "Bm"], [5, "A"]], lyric: "novi dio" }] },
    ];
    const m = tokenMap(d);
    expect(m.get(0)).toEqual([{ line: [0, 0], k: 0 }]);
    expect(m.get(1)).toEqual([{ line: [0, 0], k: 1 }, { line: [0, 1], k: 0 }]);
    expect(m.get(2)).toEqual([{ line: [0, 1], k: 1 }, { line: [1, 0], k: 0 }]);
    expect(m.get(3)).toEqual([{ line: [1, 0], k: 1 }]);
  });

  it("takt koji ponavlja akord je isti akord", () => {
    const d = data([ch("X", 0, 1, -1), ch("Am", 1, 3, 0), ch("F#", 3, 4, 0)]);
    d.lines = [{ name: "Intro", lines: [{ chords: [[2, "Am"], [7, "Am"], [12, "F#"]], lyric: null }] }];
    const m = tokenMap(d);
    expect(m.get(1)).toEqual([{ line: [0, 0], k: 0 }, { line: [0, 0], k: 1 }]);
    expect(m.get(2)).toEqual([{ line: [0, 0], k: 2 }]);
  });

  it("dio s izbrisanim akordom mapira redom koliko ima; akord van teksta nema token", () => {
    const d = data([ch("Am", 0, 1, 0), ch("G", 1, 2, 0), ch("F", 2, 3, 1), ch("E", 3, 4, 1), ch("E", 4, 5, 1), ch("D", 5, 6, 7)]);
    const m = tokenMap(d);
    expect(m.get(1)).toEqual([{ line: [0, 0], k: 1 }]);
    expect(m.get(3)).toEqual([{ line: [1, 0], k: 1 }]);
    expect(m.has(4)).toBe(false);
    expect(m.has(5)).toBe(false);
  });
});

// --- Tekst uz pjesmu: vremena stihova i riječi ---
import type { ChartSection, Word } from "../types";
import { playingChord, timedLines } from "./lyrics";

const L = (lyric: string | null, chords: [number, string][] = []) => ({ chords, lyric });
function pd(lines: ChartSection[], chords: Chord[], words: PlayerData["words"] = null): PlayerData {
  return { ...data(chords), lines, words };
}
const near = (xs: number[], ys: number[]) => xs.forEach((x, i) => expect(x).toBeCloseTo(ys[i], 3));
const W = (s: number, e: number, p: number): Word => ({ s, e, p });

describe("timedLines", () => {
  it("riječi između dva akorda se ravnomjerno rasporede", () => {
    const [l] = timedLines(pd([{ name: "Strofa", lines: [L("Ja te volim jako", [[0, "Am"], [12, "C"]])] }],
      [ch("Am", 10, 14, 0), ch("C", 14, 18, 0)]));
    near(l.words.map((w) => w.s), [10, 11.333, 12.667, 14]);
    expect(l.words[3].e).toBe(18);
    expect(l.words.every((w) => w.est)).toBe(true);
    expect([l.s, l.e, l.whole]).toEqual([10, 18, false]);
  });

  it("riječi poslije zadnjeg akorda idu do kraja akorda", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("Ja te volim", [[0, "Am"]])] }], [ch("Am", 10, 14, 0)]));
    near(l.words.map((w) => w.s), [10, 11.333, 12.667]);
    expect(l.words[2].e).toBe(14);
  });

  it("prvi stih pjesme: riječ prije akorda počinje 0,4 s ranije", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("Oj ti", [[3, "G"]])] }], [ch("G", 2, 4, 0)]));
    near(l.words.map((w) => w.s), [1.6, 2]);
    expect(l.words[0].e).toBe(2);
    expect(l.s).toBeCloseTo(1.6, 3);
  });

  it("stih bez akorada i vremena je whole, između susjeda", () => {
    const ls = timedLines(pd([{ name: "S", lines: [L("a b", [[0, "A"]]), L("bez akorda"), L("c", [[0, "C"]])] }],
      [ch("A", 0, 2, 0), ch("C", 5, 7, 0)]));
    expect(ls[0].e).toBe(2);
    expect([ls[1].whole, ls[1].s, ls[1].e]).toEqual([true, 2, 5]);
    expect(ls[1].words.every((w) => w.est && w.s === 2)).toBe(true);
    expect(ls[2].whole).toBe(false);
  });

  it("djelimična prava vremena: prava ostaju, ostale se procijene", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("a b c", [[0, "D"]])] }], [ch("D", 0.8, 3, 0)],
      [[[W(1, 1.4, 0.9), null, W(2, 2.5, 0.1)]]]));
    expect([l.words[0].s, l.words[0].e, l.words[0].est, l.words[0].low]).toEqual([1, 1.4, false, false]);
    expect([l.words[1].s, l.words[1].est]).toEqual([1.5, true]);
    expect(l.words[2].low).toBe(true);
    expect(l.e).toBe(2.5);
  });

  it("instrumentalni red je red taktova", () => {
    const ls = timedLines(pd([{ name: "Solo", lines: [L(null, [[0, "Bm"], [3, "F#"]]), L("", [[0, "E"]])] }],
      [ch("X", 0, 20, -1), ch("Bm", 20, 22, 0), ch("F#", 22, 24, 0), ch("E", 24, 26, 0)]));
    expect([ls[0].bars, ls[0].s, ls[0].e]).toEqual([true, 20, 24]);
    expect(ls[0].chords.map((c) => c.chord)).toEqual([1, 2]);
    expect(ls[0].words).toEqual([]);
    expect(ls[1].bars).toBe(true);
  });

  it("akord stoji nad riječi u čijoj je koloni, iza kraja nad zadnjom", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("Ja te", [[2, "A"], [9, "B"]])] }], [ch("A", 0, 1, 0), ch("B", 1, 2, 0)]));
    expect(l.chords.map((c) => [c.label, c.word, c.chord])).toEqual([["A", 1, 0], ["B", 1, 1]]);
  });

  it("first i naziv dijela", () => {
    const ls = timedLines(pd([{ name: "Strofa 1", lines: [L("a", [[0, "A"]]), L("b", [[0, "B"]])] },
      { name: "Refren", lines: [L("c", [[0, "C"]])] }], [ch("A", 0, 1, 0), ch("B", 1, 2, 0), ch("C", 2, 3, 1)]));
    expect(ls.map((l) => [l.name, l.first, l.sec, l.li])).toEqual([["Strofa 1", true, 0, 0], ["Strofa 1", false, 0, 1], ["Refren", true, 1, 0]]);
  });

  it("words koji nije paralelan s lines ne ruši prikaz", () => {
    const lines = [{ name: "S", lines: [L("a b", [[0, "A"]])] }, { name: "R", lines: [L("c d", [[0, "C"]])] }];
    const chords = [ch("A", 0, 2, 0), ch("C", 2, 4, 1)];
    expect(() => timedLines(pd(lines, chords, [null] as unknown as PlayerData["words"]))).not.toThrow();
    const ls = timedLines(pd(lines, chords, [[[W(0.1, 0.5, 0.9)]]]));
    expect([ls[0].words[0].est, ls[0].words[1].est, ls[1].words[0].est]).toEqual([false, true, true]);
  });

  it("sidro akorda koje ide unazad se preskače", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("a b c", [[2, "D"]])] }], [ch("D", 3, 8, 0)], [[[W(5, 5.4, 0.9), null, null]]]));
    expect(l.words[1].s).toBeGreaterThanOrEqual(5);
    for (let i = 1; i < l.words.length; i++) expect(l.words[i].s).toBeGreaterThanOrEqual(l.words[i - 1].s);
  });

  it("stih s akordima koji nisu vezani za traku je whole, bez NaN", () => {
    const ls = timedLines(pd([{ name: "S", lines: [L("a b", [[0, "G"]])] }, { name: "R", lines: [L("c", [[0, "C"]])] }],
      [ch("C", 3, 5, 1)]));
    expect(ls[0].whole).toBe(true);
    expect(ls[0].chords[0].chord).toBeNull();
    for (const l of ls) for (const x of [l.s, l.e, ...l.words.flatMap((w) => [w.s, w.e])]) expect(Number.isFinite(x)).toBe(true);
  });

  it("playingChord vraća akord koji svira", () => {
    const d = pd([], [ch("A", 1, 2, 0), ch("B", 2, 3, 0)]);
    expect([playingChord(d, 0.5), playingChord(d, 1.5), playingChord(d, 2), playingChord(d, 3)]).toEqual([-1, 0, 1, -1]);
  });
});

// --- Trenutni stih i riječ, prozor ---
import { currentLine, currentWord, followTop, lineLabel, seekTarget, windowSize, type TimedLine } from "./lyrics";

const tl = (s: number, e: number, words: [number, number][] = [], extra: Partial<TimedLine> = {}): TimedLine => ({
  sec: 0, li: 0, name: "Strofa 1", first: false, bars: false, chords: [], whole: false, s, e,
  words: words.map(([ws, we]) => ({ text: "x", s: ws, e: we, low: false, est: false })), ...extra });

describe("prozor teksta", () => {
  const lines = [tl(10, 14, [[10, 11], [12, 14]]), tl(20, 24)];

  it("currentLine: 0,4 s prije početka, u pauzi ostaje prethodni, skok nazad", () => {
    expect([9.5, 9.7, 19, 19.6, 12].map((t) => currentLine(lines, t))).toEqual([-1, 0, 0, 1, 0]);
    expect(currentLine([], 5)).toBe(-1);
  });

  it("currentWord: prije prve riječi −1, zatim zadnja započeta; whole −1", () => {
    expect([9.8, 10, 11.5, 12, 30].map((t) => currentWord(lines[0], t))).toEqual([-1, 0, 0, 1, 1]);
    expect(currentWord(tl(10, 14, [[10, 14]], { whole: true }), 12)).toBe(-1);
  });

  it("windowSize: s vratom 2/4, bez vrata 3/7, Fokus 1/4", () => {
    expect(windowSize("vrat")).toEqual({ before: 2, after: 4 });
    expect(windowSize("bez_vrata")).toEqual({ before: 3, after: 7 });
    expect(windowSize("fokus")).toEqual({ before: 1, after: 4 });
  });

  it("seekTarget skače 1 s prije stiha, ne ispod nule", () => {
    expect(seekTarget(tl(0.5, 2))).toBe(0);
    expect(seekTarget(tl(10, 12))).toBe(9);
  });

  it("lineLabel broji stihove dijela", () => {
    const ls = [tl(0, 1, [], { sec: 0, li: 0, name: "Strofa 1" }), tl(1, 2, [], { sec: 0, li: 1, name: "Strofa 1" }),
      tl(2, 3, [], { sec: 0, li: 2, name: "Strofa 1" }), tl(3, 4, [], { sec: 0, li: 3, name: "Strofa 1" }),
      tl(4, 5, [], { sec: 1, li: 0, name: "Refren" })];
    expect(lineLabel(ls, 1)).toBe("Strofa 1, stih 2 od 4");
    expect(lineLabel(ls, 4)).toBe("Refren, stih 1 od 1");
    expect(lineLabel(ls, -1)).toBe("");
  });

  it("followTop drži trenutni red na mjestu before", () => {
    const tops = [0, 40, 80, 120];
    expect([followTop(tops, 3, 2), followTop(tops, 1, 2), followTop(tops, -1, 2), followTop([], 0, 2)]).toEqual([40, 0, 0, 0]);
  });
});

// --- Popravke iz pregleda: akordi koji se nastavljaju preko stiha bez akorda, vremena unazad ---
describe("timedLines na stvarnim podacima (akord traje do sljedećeg)", () => {
  it("stih bez akorda između dva stiha dobija svoj dio vremena i postaje trenutni", () => {
    const ls = timedLines(pd([{ name: "S", lines: [L("Ja te volim", [[0, "Am"]]), L("jako jako"), L("oj ti", [[0, "C"]])] }],
      [ch("Am", 10, 20, 0), ch("C", 20, 25, 0)]));
    expect(ls[0].e).toBeCloseTo(16, 3); // 3 riječi od 5 do sljedećeg sidra
    expect([ls[1].whole, ls[1].s, ls[1].e]).toEqual([true, ls[0].e, 20]);
    expect([15, 17, 19.7].map((t) => currentLine(ls, t))).toEqual([0, 1, 2]);
  });

  it("više stihova bez akorda dijele vrijeme po broju riječi", () => {
    const ls = timedLines(pd([{ name: "S", lines: [L("a", [[0, "A"]]), L("b b"), L("c c"), L("d", [[0, "D"]])] }],
      [ch("A", 0, 10, 0), ch("D", 10, 12, 0)]));
    near([ls[0].e, ls[1].s, ls[1].e, ls[2].s, ls[2].e], [2, 2, 6, 6, 10]);
  });

  it("pravo vrijeme riječi ima prednost pred ranijim akordom: vremena ne idu unazad", () => {
    const [l] = timedLines(pd([{ name: "S", lines: [L("a b c", [[0, "D"]])] }], [ch("D", 10, 14, 0)], [[[null, W(9.5, 9.9, 0.9), null]]]));
    for (let i = 0; i < l.words.length; i++) {
      expect(l.words[i].e).toBeGreaterThanOrEqual(l.words[i].s);
      if (i) expect(l.words[i].s).toBeGreaterThanOrEqual(l.words[i - 1].s);
    }
    expect([l.words[1].s, l.words[1].est]).toEqual([9.5, false]);
  });
});

describe("tekst uz pjesmu: i podaci editora", () => {
  it("timedLines prima samo akorde, redove i vremena riječi (ReviewData)", async () => {
    const { timedLines } = await import("./lyrics");
    const d = data([ch("Am", 1, 2, 0), ch("C", 2, 3, 0), ch("G", 3, 4, 0), ch("F", 4, 5, 1), ch("E", 5, 6, 1)]);
    const slim = { chords: d.chords, lines: d.lines, words: null };
    expect(timedLines(slim).map((l) => l.words.length)).toEqual(timedLines(d).map((l) => l.words.length));
  });
});

describe("timedLines sa spojenim akordom", () => {
  it("nastavak spojenog akorda nosi isti akord, ali nije sidro vremena", () => {
    const ls = timedLines(pd([{ name: "S", lines: [L("ja te volim", [[0, "Bm"], [6, "F#"]]), L("ti me ne", [[0, "F#"], [6, "Bm"]])] }],
      [ch("Bm", 10, 12, 0), ch("F#", 12, 16, 0), ch("Bm", 16, 18, 0)]));
    expect(ls[1].chords.map((c) => [c.chord, c.cont])).toEqual([[1, true], [2, false]]);
    expect(ls[0].chords.map((c) => c.cont)).toEqual([false, false]);
    expect(ls[1].words[0].s).toBeGreaterThanOrEqual(ls[0].words[2].s); // „ti“ nije usidren na početak F# (12 s)
    expect(ls[1].words[2].s).toBe(16);
  });
});
