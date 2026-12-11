import { describe, expect, it } from "vitest";
import type { TimedLine } from "../player/lyrics";
import { canMoveTo, chordAbove, startAt, chordOptions, lineState, neighborWord, nextToCheck, nudgeStart, textSummary, wordCounts } from "./uzpjesmu";

const w = (text: string, s: number, e: number, est = false) => ({ text, s, e, low: false, est });

function line(): TimedLine {
  return {
    sec: 0, li: 0, name: "Strofa", first: true, bars: false, whole: false, s: 1, e: 3,
    words: [w("Ja", 1, 1.4), w("te", 1.5, 1.9), w("volim", 2, 2.6), w("jako", 2.7, 3)],
    chords: [{ label: "Am", chord: 0, word: 0, flag: false, cont: false }, { label: "C", chord: 1, word: 2, flag: true, cont: false }],
  };
}

describe("pogled Uz pjesmu: pomoćne funkcije", () => {
  it("prijedlozi analize: oznaka, pa dur, mol i 7 istog korijena", () => {
    expect(chordOptions("E7")).toEqual(["E7", "E", "Em"]);
    expect(chordOptions("F#m")).toEqual(["F#m", "F#", "F#7"]);
    expect(chordOptions("Bb")).toEqual(["Bb", "Bbm", "Bb7"]);
    expect(chordOptions("")).toEqual([]);
  });

  it("susjedna riječ, samo ako je slobodna (akord ne preskače drugi akord)", () => {
    expect(neighborWord(line(), 0, 1)).toBe(1);
    expect(neighborWord(line(), 2, -1)).toBe(1);
    expect(neighborWord(line(), 1, 1)).toBeNull(); // „volim“ već ima akord
    expect(neighborWord(line(), 3, 1)).toBeNull();
    expect(neighborWord(line(), 0, -1)).toBeNull();
  });

  it("povlačenje: slobodna riječ između susjednih akorada", () => {
    expect(canMoveTo(line(), 0, 1)).toBe(true);
    expect(canMoveTo(line(), 0, 3)).toBe(false); // preko C
    expect(canMoveTo(line(), 1, 0)).toBe(false); // zauzeto
    expect(canMoveTo(line(), 1, 3)).toBe(true);
    expect(canMoveTo(line(), 1, 2)).toBe(false); // ista riječ: nema pomjeranja
  });

  it("početak riječi ±0,05 s, ne preko početka prethodne ni kraja svoje", () => {
    expect(nudgeStart(line(), 2, -1)).toEqual({ s: 1.95, e: 2.6 });
    expect(nudgeStart(line(), 2, 1)).toEqual({ s: 2.05, e: 2.6 });
    const l = line();
    l.words[1].s = 1.03;
    expect(nudgeStart(l, 1, -1)).toBeNull(); // 0,98 < 1 (početak „Ja“)
    l.words[3] = w("jako", 2.97, 3);
    expect(nudgeStart(l, 3, 1)).toBeNull(); // 3,02 > kraj riječi
    expect(nudgeStart(line(), 0, -1, 2)).toBeNull(); // ispod nule
  });

  it("akord iznad riječi", () => {
    expect(chordAbove(line(), 2)).toBe(1);
    expect(chordAbove(line(), 1)).toBeNull();
  });

  it("početak akorda na traci prati riječ samo kad akord tu počinje i riječ ima pravo vrijeme", () => {
    expect(startAt(line(), 2)).toEqual({ chord: 1, s: 2 });
    expect(startAt(line(), 1)).toBeNull(); // nema akorda
    const cont = line();
    cont.chords[1].cont = true; // nastavak spojenog akorda: početak je u ranijem redu
    expect(startAt(cont, 2)).toBeNull();
    const est = line();
    est.words[2].est = true;
    expect(startAt(est, 2)).toBeNull();
  });
});

describe("Stanje teksta (plan 2B)", () => {
  const L = (words: { low?: boolean; est?: boolean; izvor?: "whisper" | "kucanje" | "lrc" | "rucno" }[], bars = false): TimedLine => ({
    sec: 0, li: 0, name: "Strofa", first: false, bars, whole: false, s: 0, e: 1,
    words: words.map((x) => ({ text: "x", s: 0, e: 1, low: !!x.low, est: !!x.est, izvor: x.izvor })), chords: [],
  });

  it("stanje stiha: čeka, iz kucanja, provjeri, poravnato; taktovi nemaju stanje", () => {
    expect(lineState(L([{ est: true }, { est: true }]))).toBe("ceka");
    expect(lineState(L([{ izvor: "kucanje" }, { est: true }]))).toBe("kucnuto");
    expect(lineState(L([{ izvor: "lrc" }, { est: true }]))).toBe("kucnuto");
    expect(lineState(L([{ izvor: "whisper" }, { low: true, izvor: "whisper" }]))).toBe("provjeri");
    expect(lineState(L([{ izvor: "whisper" }, { izvor: "rucno" }, { est: true }]))).toBe("poravnato");
    expect(lineState(L([], true))).toBeNull();
  });

  it("zbir i sljedeći za provjeru (kružno)", () => {
    const ls = [L([{ izvor: "whisper" }]), L([{ est: true }]), L([], true), L([{ low: true }]), L([{ izvor: "kucanje" }])];
    expect(textSummary(ls)).toEqual({ poravnato: 1, provjeri: 1, kucnuto: 1, ceka: 1 });
    expect(nextToCheck(ls, 0)).toBe(1);
    expect(nextToCheck(ls, 1)).toBe(3);
    expect(nextToCheck(ls, 3)).toBe(1);
    expect(nextToCheck([L([{ izvor: "whisper" }])], 0)).toBeNull();
  });
});

describe("Poravnaj s vokalom: poruka", () => {
  it("broji riječi s vremenom i one za provjeru", () => {
    const W = (p: number) => ({ s: 0, e: 1, p });
    expect(wordCounts([[[W(0.9), null, W(0.1)], null], [[W(0.29)]]])).toEqual({ vrijeme: 3, provjeri: 2 });
    expect(wordCounts(null)).toEqual({ vrijeme: 0, provjeri: 0 });
  });
});
