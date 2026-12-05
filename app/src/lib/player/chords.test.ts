import { describe, expect, it } from "vitest";
import type { Chord } from "../types";
import { nowAndNext, playable } from "./chords";

const ch = (c: string, s: number, e: number, sec = 0): Chord => ({ c, s, e, sec, flag: false, confirmed: true });
const song = [ch("X", 0, 2, -1), ch("Bm", 2, 4), ch("Bm", 4, 5), ch("F#", 5, 7), ch("N", 7, 8), ch("E", 8, 10), ch("X", 10, 12, -1)];

describe("akordi u playeru", () => {
  it("playable izbacuje X i N i spaja susjedne iste", () => {
    expect(playable(song).map((c) => [c.c, c.s, c.e])).toEqual([["Bm", 2, 5], ["F#", 5, 7], ["E", 8, 10]]);
  });

  it("prije prvog akorda nema trenutnog, sljedeći teku od prvog", () => {
    const r = nowAndNext(playable(song), 1);
    expect(r.now).toBeNull();
    expect(r.next.map((n) => [n.chord.c, n.in])).toEqual([["Bm", 1], ["F#", 4], ["E", 7]]);
  });

  it("u sredini: trenutni, preostalo vrijeme i sljedeći", () => {
    const r = nowAndNext(playable(song), 3);
    expect(r.now?.c).toBe("Bm");
    expect(r.left).toBe(2);
    expect(r.next.map((n) => n.chord.c)).toEqual(["F#", "E"]);
    expect(nowAndNext(playable(song), 3, 1).next.length).toBe(1);
  });

  it("u rupi (N) nema trenutnog; zadnji akord nema sljedećih; X na kraju se preskače", () => {
    expect(nowAndNext(playable(song), 7.5).now).toBeNull();
    expect(nowAndNext(playable(song), 7.5).next[0].chord.c).toBe("E");
    const end = nowAndNext(playable(song), 9);
    expect(end.now?.c).toBe("E");
    expect(end.next).toEqual([]);
    expect(nowAndNext(playable(song), 11).now).toBeNull();
  });
});
