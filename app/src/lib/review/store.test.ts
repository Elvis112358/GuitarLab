import { describe, expect, it } from "vitest";
import { ApiError } from "../api";
import type { Chord, ReviewData } from "../types";
import { applyMessage, errorLine, ReviewStore, type ReviewApi } from "./store.svelte";

const ch = (c: string, s: number, e: number, confirmed = false): Chord => ({ c, s, e, sec: 0, flag: !confirmed, confirmed });

function sample(): ReviewData {
  return {
    song: "X", transpose: 0, reviewed: false, beat_grid: [0, 1, 2, 3], warnings: [], sections: [],
    chords: [ch("Am", 0, 1), ch("C", 1, 2), ch("G", 2, 3, true)],
    lines: [{ name: "Strofa", lines: [{ chords: [[0, "Am"], [3, "C"], [6, "G"]], lyric: "ja ti on" }] }],
  };
}

function fakeApi(get: () => Promise<ReviewData>, reply: (route: string, body: Record<string, unknown>) => unknown = () => ({})) {
  const calls: { route: string; body: Record<string, unknown> }[] = [];
  const api: ReviewApi = {
    get: () => get(),
    post: async <T,>(_id: string, route: string, body: Record<string, unknown>) => {
      calls.push({ route, body });
      return reply(route, body) as T;
    },
  };
  return { api, calls };
}

describe("ReviewStore", () => {
  it("pamti izbor analize iz podataka i iz 409", async () => {
    const A = [{ nivo: "duboka", datum: "", model: "v4", dodaci: [], startna: true }, { nivo: "brza", datum: "", model: "v4", dodaci: [], startna: false }];
    const ok = new ReviewStore("s", fakeApi(async () => ({ ...sample(), analize: A, aktivna: "brza", osnova: "duboka" }) as ReviewData).api);
    await ok.load();
    expect(ok.izbor).toEqual({ analize: A, aktivna: "brza", osnova: "duboka" });
    const prep = new ReviewStore("s", fakeApi(async () => {
      throw new ApiError(409, "Pregled nije pripremljen", { priprema: true, analize: A, aktivna: "brza", osnova: null });
    }).api);
    await prep.load();
    expect(prep.izbor).toEqual({ analize: A, aktivna: "brza", osnova: null });
  });

  it("učita podatke; 409 s priprema daje stanje priprema", async () => {
    const ok = new ReviewStore("s", fakeApi(async () => sample()).api);
    await ok.load();
    expect(ok.state).toBe("spremno");
    expect(ok.data?.chords.length).toBe(3);
    const prep = new ReviewStore("s", fakeApi(async () => { throw new ApiError(409, "Pregled nije pripremljen", { priprema: true }); }).api);
    await prep.load();
    expect(prep.state).toBe("priprema");
    const bad = new ReviewStore("s", fakeApi(async () => { throw new ApiError(404, "Pjesma nema akordi.txt"); }).api);
    await bad.load();
    expect(bad.state).toBe("greska");
    expect(bad.error).toBe("Pjesma nema akordi.txt");
  });

  it("post uvijek šalje data uz ostala polja", async () => {
    const f = fakeApi(async () => sample(), () => ({ suggest: [0] }));
    const s = new ReviewStore("s", f.api);
    await s.load();
    await s.post("sections/vocal");
    await s.post("chord", { k: 1, label: "Em" });
    expect(f.calls.map((c) => c.route)).toEqual(["sections/vocal", "chord"]);
    for (const c of f.calls) expect((c.body.data as ReviewData).chords.length).toBe(3);
    expect(f.calls[1].body.k).toBe(1);
  });

  it("apply zamijeni podatke i označi izmjenu; tek save čisti dirty", async () => {
    const f = fakeApi(async () => sample(), (route) => (route === "save" ? { path: "gt.json", reviewed: true } : {}));
    const s = new ReviewStore("s", f.api);
    await s.load();
    expect(s.dirty).toBe(false);
    const next = { ...sample(), chords: [ch("Em", 0, 3)], summary: { zadrzano: 0 } };
    const summary = s.apply(next);
    expect(summary).toEqual({ zadrzano: 0 });
    expect(s.data?.chords.map((c) => c.c)).toEqual(["Em"]);
    expect("summary" in (s.data ?? {})).toBe(false);
    expect(s.dirty).toBe(true);
    await s.save(true);
    expect(s.dirty).toBe(false);
    expect(s.data?.reviewed).toBe(true);
  });

  it("brisanje akorda: vrijeme preuzme prethodni, brojač i dirty", async () => {
    const s = new ReviewStore("s", fakeApi(async () => sample()).api);
    await s.load();
    expect(s.remove(1)).toBe(0);
    expect(s.data?.chords.map((c) => [c.c, c.s, c.e])).toEqual([["Am", 0, 2], ["G", 2, 3]]);
    expect(s.data?.deleted).toBe(1);
    expect(s.selected).toBe(0);
    expect(s.dirty).toBe(true);
  });

  it("brisanje između dva ista akorda broji oba nestala (spojeni susjed)", async () => {
    const d = sample();
    d.chords = [ch("Am", 0, 1), ch("G", 1, 2), ch("Am", 2, 3)];
    const s = new ReviewStore("s", fakeApi(async () => d).api);
    await s.load();
    expect(s.remove(1)).toBe(0);
    expect(s.data?.chords.map((c) => [c.c, c.s, c.e])).toEqual([["Am", 0, 3]]);
    expect(s.data?.deleted).toBe(2);
  });

  it("realIndex broji akorde bez X", async () => {
    const d = sample();
    d.chords.unshift({ c: "X", s: -1, e: 0, sec: -1, flag: false, confirmed: true });
    const s = new ReviewStore("s", fakeApi(async () => d).api);
    await s.load();
    expect(s.realIndex(2)).toBe(1);
  });

  it("openText bez prijedloga traži tekst sa servera", async () => {
    const text = ["[Strofa]", "Am C G", "ja ti on"].join("\n");
    const { api, calls } = fakeApi(async () => sample(), (route) => route === "chart/text" ? { text } : {});
    const s = new ReviewStore("s", api);
    await s.load();
    const t = await s.openText();
    expect(calls.map((c) => c.route)).toEqual(["chart/text"]);
    expect(calls[0].body.data).toBeTruthy();
    expect(t).toEqual({ text, report: null });
  });

  it("openText s prijedlogom ne traži server", async () => {
    const { api, calls } = fakeApi(async () => sample());
    const s = new ReviewStore("s", api);
    await s.load();
    const report = { naziv: "Solo · Strofa", prazno: 0, visak: [] };
    const text = ["[Solo · Strofa]", "| Am |"].join("\n");
    const t = await s.openText({ text, report });
    expect(calls).toEqual([]);
    expect(t).toEqual({ text, report });
  });

  it("greška provjere vraća red", async () => {
    const { api, calls } = fakeApi(async () => sample(), () => ({ error: "red 3: nepoznat akord Hx", line: 3 }));
    const s = new ReviewStore("s", api);
    await s.load();
    const text = ["[Strofa]", "Am", "Hx"].join("\n");
    const m = await s.check(text);
    expect(calls[0]).toMatchObject({ route: "chart/check", body: { text } });
    expect(m).toEqual({ kind: "err", text: "red 3: nepoznat akord Hx", line: 3 });
  });

  it("applyText upiše tekst, primijeni podatke i vrati sažetak", async () => {
    const next = { ...sample(), chords: [ch("Am", 0, 3)], summary: { zadrzano: 1, izbrisano: 2, dodano: 0, promijenjeno: 0 } };
    const { api, calls } = fakeApi(async () => sample(), () => next);
    const s = new ReviewStore("s", api);
    await s.load();
    s.selected = 2;
    const text = ["[Strofa]", "Am"].join("\n");
    const summary = await s.applyText(text);
    expect(calls[0]).toMatchObject({ route: "chart", body: { text } });
    expect(summary).toEqual({ zadrzano: 1, izbrisano: 2, dodano: 0, promijenjeno: 0 });
    expect(s.data?.chords.map((c) => c.c)).toEqual(["Am"]);
    expect(s.dirty).toBe(true);
    expect(s.selected).toBe(-1);
  });
});

describe("poruke pogleda Tekst", () => {
  it("applyMessage", () => {
    expect(applyMessage({ zadrzano: 196, izbrisano: 1, dodano: 1, promijenjeno: 0 })).toEqual({
      kind: "ok", text: "akordi.txt sačuvan. Akordi: zadržano 196, izbrisano 1, dodano 1 (novi i promijenjeni imaju „?“). Spremi nacrt." });
    expect(applyMessage({ zadrzano: 5, izbrisano: 0, dodano: 0, promijenjeno: 0 }).text)
      .toBe("akordi.txt sačuvan. Akordi: zadržano 5. Spremi nacrt.");
    expect(applyMessage(null)).toEqual({ kind: "err", text: "Tekst je sasvim drugačiji od trake, pa je sve poravnato iznova. Spremi nacrt." });
  });

  it("errorLine iz poruke servera", () => {
    expect(errorLine("red 12: nepoznat akord")).toBe(12);
    expect(errorLine("Tekst je prevelik")).toBeNull();
  });
});
