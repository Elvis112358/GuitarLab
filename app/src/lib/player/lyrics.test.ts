import { describe, expect, it } from "vitest";
import type { Chord, PlayerData } from "../types";
import { activeToken, segments, tokenMap } from "./lyrics";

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
    expect(m.get(1)).toEqual({ line: [0, 0], k: 0 });
    expect(m.get(3)).toEqual({ line: [0, 1], k: 0 });
    expect(m.get(5)).toEqual({ line: [1, 0], k: 1 });
    expect(m.has(0)).toBe(false);
  });

  it("dio s izbrisanim akordom mapira redom koliko ima; akord van teksta nema token", () => {
    const d = data([ch("Am", 0, 1, 0), ch("G", 1, 2, 0), ch("F", 2, 3, 1), ch("E", 3, 4, 1), ch("E", 4, 5, 1), ch("D", 5, 6, 7)]);
    const m = tokenMap(d);
    expect(m.get(1)).toEqual({ line: [0, 0], k: 1 });
    expect(m.get(3)).toEqual({ line: [1, 0], k: 1 });
    expect(m.has(4)).toBe(false);
    expect(m.has(5)).toBe(false);
  });

  it("activeToken nalazi token akorda koji svira", () => {
    const d = data([ch("X", 0, 1, -1), ch("Am", 1, 2, 0), ch("C", 2, 3, 0)]);
    const m = tokenMap(d);
    expect(activeToken(d, m, 2.5)).toEqual({ line: [0, 0], k: 1 });
    expect(activeToken(d, m, 0.5)).toBeNull();
    expect(activeToken(d, m, 9)).toBeNull();
  });

  it("segments dijeli stih po kolonama akorada", () => {
    expect(segments({ chords: [[0, "Am"], [6, "C"]], lyric: "Ja te volim" })).toEqual([
      { k: 0, chord: "Am", text: "Ja te " }, { k: 1, chord: "C", text: "volim" }]);
    expect(segments({ chords: [[3, "G"]], lyric: "Oj ti" })).toEqual([{ k: null, chord: "", text: "Oj " }, { k: 0, chord: "G", text: "ti" }]);
    expect(segments({ chords: [[0, "F"], [3, "E"]], lyric: "" })).toEqual([{ k: 0, chord: "F", text: "" }, { k: 1, chord: "E", text: "" }]);
    expect(segments({ chords: [[0, "F"], [3, "E"]], lyric: null })).toEqual([{ k: 0, chord: "F", text: "" }, { k: 1, chord: "E", text: "" }]);
  });
});
