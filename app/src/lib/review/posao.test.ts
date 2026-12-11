import { describe, expect, it, vi } from "vitest";
import { pasteLyrics } from "./posao";

describe("Zalijepi tekst: tok", () => {
  it("običan tekst: posao rijeci pa tekst/akordi, bez tekst/pripremi (nacrt još nema stihova)", async () => {
    const calls: string[] = [];
    const post = vi.fn(async (route: string) => {
      calls.push(route);
      if (route === "tekst/pripremi") throw new Error("Pjesma nema teksta: prvo Zalijepi tekst");
      if (route === "tekst/zalijepi") return { tekst: "ceka_poravnanje" };
      return { lines: [], chords: [] };
    });
    const run = vi.fn(async () => { calls.push("posao rijeci"); });
    const r = await pasteLyrics(post, run, "prvi stih\n");
    expect(calls).toEqual(["tekst/zalijepi", "posao rijeci", "tekst/akordi"]);
    expect(r).toEqual({ lines: [], chords: [] });
  });
  it(".lrc: odgovor zalijepi je već nacrt, bez posla", async () => {
    const run = vi.fn();
    const r = await pasteLyrics(async () => ({ lines: [1] }), run, "[00:01.00]prvi");
    expect(run).not.toHaveBeenCalled();
    expect(r).toEqual({ lines: [1] });
  });
});
