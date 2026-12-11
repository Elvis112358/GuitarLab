import { describe, expect, it } from "vitest";
import type { Chord } from "../types";
import type { TimedLine } from "../player/lyrics";
import { count, firstChordOfLine, lineCleared, moveFor, paletteBlocked, nextLyricLine, palette, restore, snapTap, snapshot, tapChord, wordAtTime } from "./kucanje";

const C = (c: string, s: number, e: number): Chord => ({ c, s, e, sec: 0, flag: false, confirmed: false });

describe("Kucaj uz pjesmu", () => {
  const grid = [0, 0.5, 1, 1.5, 2];

  it("privlačenje na dobu ili pola dobe, samo kad je uključeno", () => {
    expect(snapTap(grid, 0.93, false, true)).toBe(1);
    expect(snapTap(grid, 0.7, false, true)).toBe(0.5);
    expect(snapTap(grid, 0.7, true, true)).toBe(0.75);
    expect(snapTap(grid, 0.7, true, false)).toBe(0.7);
    expect(snapTap([], 0.7, true, true)).toBe(0.7);
  });

  it("paleta: oznake redom prvog javljanja, bez X i N, najviše 7", () => {
    const ch = ["X", "Am", "C", "Am", "N", "G", "F", "E", "Dm", "B7", "H"].map((c, i) => C(c, i, i + 1));
    expect(palette(ch)).toEqual(["Am", "C", "G", "F", "E", "Dm", "B7"]);
  });

  it("udarac pomjera početak akorda i potvrđuje ga; poništavanje vraća stara vremena", () => {
    const ch = [C("Am", 0, 2), C("C", 2, 4), C("G", 4, 6)];
    const snap = snapshot(ch);
    expect(tapChord(ch, 1, 2.5)).toBe(true);
    expect(ch[0].e).toBe(2.5);
    expect(ch[1]).toMatchObject({ s: 2.5, confirmed: true });
    expect(tapChord(ch, 0, 1)).toBe(false); // prvi akord nema početak koji se kuca
    expect(tapChord(ch, 3, 1)).toBe(false); // iza kraja pjesme
    restore(ch, snap);
    expect(ch.map((c) => [c.s, c.e, c.confirmed])).toEqual([[0, 2, false], [2, 4, false], [4, 6, false]]);
  });

  const w = (text: string, s: number, e: number, est = false) => ({ text, s, e, low: false, est });
  const line = (bars = false): TimedLine => ({
    sec: 0, li: 0, name: "S", first: true, bars, whole: false, s: 1, e: 4,
    words: [w("Ja", 1, 1.5), w("te", 1.6, 2), w("volim", 2.2, 3, true), w("jako", 3.1, 4)],
    chords: [{ label: "Am", chord: 3, word: 0, flag: false, cont: true }, { label: "C", chord: 4, word: 1, flag: false, cont: false }],
  });

  it("prvi akord stiha koji počinje u stihu; riječ koja se pjeva u trenutku", () => {
    expect(firstChordOfLine(line())).toBe(4);
    expect(firstChordOfLine({ ...line(), chords: [] })).toBeNull();
    expect(wordAtTime(line(), 0.5)).toBe(0); // prije prve riječi: prva
    expect(wordAtTime(line(), 1.55)).toBe(1); // u razmaku: sljedeća
    expect(wordAtTime(line(), 2.5)).toBe(3); // procijenjena riječ se preskače
    expect(wordAtTime(line(), 9)).toBeNull();
  });

  it("sljedeći stih s tekstom (taktovi se preskaču)", () => {
    const ls = [line(), line(true), line()];
    expect(nextLyricLine(ls, 1)).toBe(2);
    expect(nextLyricLine(ls, 0)).toBe(0);
    expect(nextLyricLine(ls, 3)).toBeNull();
  });
});

describe("Završi kucanje: akord iznad riječi koja se pjeva", () => {
  const w = (text: string, s: number, e: number, est = false) => ({ text, s, e, low: false, est });
  const ln = (): TimedLine => ({
    sec: 1, li: 2, name: "S", first: false, bars: false, whole: false, s: 1, e: 4,
    words: [w("Od", 1, 1.4), w("pre", 1.5, 1.9), w("pare", 2, 2.6), w("godina", 2.7, 4)],
    chords: [{ label: "Bm", chord: 5, word: 2, flag: false, cont: false }, { label: "G", chord: 6, word: 3, flag: false, cont: false }],
  });

  it("kucnut ranije: ide na riječ koja se tada pjeva", () => {
    expect(moveFor([ln()], 5, 1.2)).toEqual({ li: 0, ci: 0, word: 0, sec: 1, line: 2 });
  });
  it("ista riječ, zauzeta riječ, nastavak spojenog akorda ili bez vremena riječi: ništa", () => {
    expect(moveFor([ln()], 5, 2.1)).toBeNull();
    expect(moveFor([ln()], 5, 3)).toBeNull(); // „godina“ ima G
    const est = ln();
    est.words[0].est = est.words[1].est = true;
    expect(moveFor([est], 5, 1.2)).toBeNull(); // „Od“ i „pre“ su procjena: pjeva se „pare“
    const cont = ln();
    cont.chords[0].cont = true;
    expect(moveFor([cont], 5, 1.2)).toBeNull();
    expect(moveFor([{ ...ln(), bars: true }], 5, 1.2)).toBeNull();
  });
  it("broj uz riječ", () => {
    expect([1, 2, 5, 11, 21, 22].map((n) => count(n, "stih", "stiha", "stihova"))).toEqual(
      ["1 stih", "2 stiha", "5 stihova", "11 stihova", "21 stih", "22 stiha"]);
  });
});

describe("Paleta ne spaja akorde", () => {
  it("oznaka jednaka susjednom akordu bi spojila dva akorda: odbija se", () => {
    const ch = [C("X", 0, 1), C("C", 1, 2), C("Gm", 2, 3), C("C", 3, 4), C("Gm", 4, 5)];
    expect(paletteBlocked(ch, 3, "Gm")).toMatch(/spojio/); // sljedeći je Gm
    expect(paletteBlocked(ch, 3, "Dm")).toBeNull();
    expect(paletteBlocked(ch, 3, "C")).toBeNull(); // ista oznaka: samo udarac
    expect(paletteBlocked(ch, 2, "C")).toMatch(/spojio/); // prethodni je C
    expect(paletteBlocked(ch, 1, "Gm")).toMatch(/spojio/);
    expect(paletteBlocked(ch, 0, "Gm")).toMatch(/van teksta/);
  });
});

describe("Poruke kucanja", () => {
  it("kasniji stihovi koji su izgubili vremena", () => {
    expect(lineCleared(0)).toBe("");
    expect(lineCleared(1)).toBe(" Kasniji stih koji je počinjao prije ovog udarca čeka svoj udarac (1 stih).");
    expect(lineCleared(3)).toMatch(/\(3 stiha\)/);
  });
  it("broj palete veći od palete i kraj pjesme imaju poruku", () => {
    const ch = [C("C", 0, 1), C("Gm", 1, 2)];
    expect(paletteBlocked(ch, 0, undefined)).toMatch(/Paleta ima samo/);
    expect(paletteBlocked(ch, 2, "C")).toMatch(/kraja pjesme/);
  });
});
