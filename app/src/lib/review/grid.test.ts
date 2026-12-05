import { describe, expect, it } from "vitest";
import type { Chord } from "../types";
import { arrowTarget, beatLen, chordSections, nearestBeat, regrid, snapped } from "./grid";

const g = [0, 0.5, 1, 1.5, 2];
const ch = (c: string, s: number, e: number, sec: number): Chord => ({ c, s, e, sec, flag: false, confirmed: true });

describe("mreža doba", () => {
  it("dužina dobe i najbliža doba", () => {
    expect(beatLen(g, 0.7)).toBe(0.5);
    expect(beatLen([], 3)).toBe(0.5);
    expect(nearestBeat(g, 0.7)).toBe(0.5);
    expect(nearestBeat([], 0.7)).toBe(0.7);
  });

  it("lijepi se samo unutar četvrtine dobe", () => {
    expect(snapped(g, 0.6)).toBe(0.5);
    expect(snapped(g, 0.75)).toBe(0.75);
  });

  it("strelica: na sljedeću/prethodnu dobu, sa Shift četvrtina dobe", () => {
    expect(arrowTarget(g, 1, 1, false)).toBe(1.5);
    expect(arrowTarget(g, 1, -1, false)).toBe(0.5);
    expect(arrowTarget(g, 1.2, 1, false)).toBe(1.5);
    expect(arrowTarget(g, 1.2, -1, false)).toBe(1);
    expect(arrowTarget(g, 1, 1, true)).toBe(1.125);
  });

  it("×2 dodaje sredine, ÷2 ostavlja svaku drugu", () => {
    expect(regrid([0, 1, 2], 2)).toEqual([0, 0.5, 1, 1.5, 2]);
    expect(regrid(g, 0.5)).toEqual([0, 1, 2]);
  });
});

describe("dijelovi iz akorada", () => {
  it("susjedni akordi istog dijela čine dio; X se preskače", () => {
    const chords = [ch("X", 0, 1, -1), ch("Am", 1, 2, 0), ch("C", 2, 3, 0), ch("G", 3, 4, 1)];
    expect(chordSections(chords, [{ name: "Uvod", lines: [] }, { name: "Refren", lines: [] }])).toEqual([
      { sec: 0, name: "Uvod", s: 1, e: 3 }, { sec: 1, name: "Refren", s: 3, e: 4 }]);
  });
});
