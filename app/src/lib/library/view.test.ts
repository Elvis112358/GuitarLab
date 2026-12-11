import { describe, expect, test } from "vitest";
import type { Faza, Job, SongState } from "../types";
import { activeJob, fazeView, fold, gotovoRed, groupBySource, jobLabel, keyName, pollDelay, stepStates } from "./view";

const song = (id: string, title: string, artist: string, source = "training", posao: Job | null = null): SongState => ({
  id, title, artist, source, source_name: source === "training" ? "Trening" : "Batch 2", akordi: "nacrt", trake: "nema",
  guitar_share: null, guitar_model: null, key: null, tempo: null, chords: [], posao,
});
const job = (over: Partial<Job>): Job => ({
  id: "p1", song_id: "x", kind: "analiza", lane: "teski", steps: ["razdvajanje", "akordi"], state: "radi",
  command: "razdvajanje", step: "razdvajanje", progress: 0, error: null, nivo: null, phases: [], pocetak: 0,
  korak_pocetak: null, ...over,
});

const SONGS = [
  song("training:Smak - Ljudi", "Ljudi nije fer", "Smak"),
  song("training:Bajaga - Godine", "Godine prolaze", "Bajaga"),
  song("batch2:Bijelo Dugme - Đurđevdan", "Đurđevdan", "Bijelo Dugme", "batch2"),
  song("batch2:Atomsko - Johnny", "Johnny", "Atomsko Sklonište", "batch2"),
];

describe("library view", () => {
  test("fold ignores case and diacritics, đ is dj", () => {
    expect(fold("Đurđevdan ŠĆŽČ")).toBe("djurdjevdan sczc");
  });
  test("groups keep the source order and sort inside", () => {
    const g = groupBySource(SONGS, "", "naziv");
    expect(g.map((x) => x.source)).toEqual(["training", "batch2"]);
    expect(g[0].songs.map((s) => s.title)).toEqual(["Godine prolaze", "Ljudi nije fer"]);
    expect(g[1].name).toBe("Batch 2");
  });
  test("sort by artist then title", () => {
    const g = groupBySource(SONGS, "", "izvodjac");
    expect(g[1].songs.map((s) => s.artist)).toEqual(["Atomsko Sklonište", "Bijelo Dugme"]);
  });
  test("search with or without diacritics, empty groups dropped", () => {
    for (const q of ["djurdjevdan", "ĐURĐ", "dugme"]) {
      const g = groupBySource(SONGS, q, "naziv");
      expect(g.map((x) => x.songs.map((s) => s.title))).toEqual([["Đurđevdan"]]);
    }
    expect(groupBySource(SONGS, "sklonis", "naziv")[0].songs[0].title).toBe("Johnny");
  });
  test("job labels", () => {
    expect(jobLabel(job({ state: "ceka" }))).toBe("Čeka na red");
    expect(jobLabel(job({}))).toBe("Razdvajanje traka");
    expect(jobLabel(job({ step: "becruily_guitar" }))).toBe("Razdvajanje traka: gitara (becruily)");
    expect(jobLabel(job({ command: "akordi", step: "akordi" }))).toBe("Akordi i tempo");
    expect(jobLabel(job({ command: "gitara", step: "gitara" }))).toBe("Note gitare");
    expect(jobLabel(job({ state: "greska", error: "Nema fajla" }))).toBe("Greška: Nema fajla");
    expect(jobLabel(job({ state: "otkazano" }))).toBe("Otkazano");
  });
  test("step states follow the current command", () => {
    expect(stepStates(job({ command: "akordi" }))).toEqual([
      { label: "Razdvajanje traka", state: "gotovo" }, { label: "Akordi i tempo", state: "radi" }]);
    expect(stepStates(job({ state: "ceka", command: null }))).toEqual([
      { label: "Razdvajanje traka", state: "ceka" }, { label: "Akordi i tempo", state: "ceka" }]);
    expect(stepStates(job({ state: "gotovo" })).every((s) => s.state === "gotovo")).toBe(true);
  });
  test("active job and polling speed", () => {
    expect(activeJob(song("a", "a", "", "training", job({ state: "gotovo" })))).toBe(false);
    expect(pollDelay(SONGS)).toBe(10000);
    expect(pollDelay([...SONGS, song("b", "b", "", "training", job({ state: "ceka" }))])).toBe(1000);
  });
  test("key names in local notation", () => {
    expect(keyName("Bm")).toBe("h-mol");
    expect(keyName("C")).toBe("C-dur");
    expect(keyName("F#m")).toBe("fis-mol");
    expect(keyName("A#")).toBe("B-dur");
    expect(keyName("D#m")).toBe("dis-mol");
    expect(keyName(null)).toBe("–");
  });
});

test("oznake poslova za glavni i prateći vokal i SW klavir", () => {
  expect(jobLabel(job({ command: "karaoke", step: "karaoke" }))).toBe("Glavni i prateći vokal");
  expect(jobLabel(job({ command: "klavir_sw", step: "spremanje" }))).toBe("Klavir (SW): spremanje");
  expect(stepStates(job({ steps: ["karaoke", "akordi"], command: "karaoke" })).map((s) => s.label)).toEqual(["Glavni i prateći vokal", "Akordi i tempo"]);
});


const faza = (id: string, stanje: Faza["stanje"], procjena_s: number | null, trajanje_s: number | null = null): Faza => ({
  id, koraci: [id], procjena_s, trajanje_s, stanje,
});

describe("fazeView", () => {
  const radi = (procjena: number | null, korak_pocetak: number | null = 1000, ostale: Faza[] = []) =>
    job({ command: "akordi", step: "akordi", korak_pocetak, phases: [faza("razdvajanje", "gotovo", 90, 80), faza("akordi", "radi", procjena), ...ostale] });

  test("puni se po procjeni", () => {
    const v = fazeView(radi(100), 1060);
    expect(v.faze.map((f) => f.fill)).toEqual([1, expect.closeTo(0.6, 5)]);
    expect(v.faze[1].puls).toBe(false);
    expect(v.ostalo).toBe("još oko 1 min");
  });
  test("najviše 95 %", () => expect(fazeView(radi(100), 1200).faze[1].fill).toBe(0.95));
  test("bez procjene pulsira", () => {
    const v = fazeView(radi(null), 1060);
    expect(v.faze[1]).toMatchObject({ fill: 0, puls: true });
    expect(v.ostalo).toBe("");
  });
  test("ostalo sabira faze koje čekaju", () => {
    expect(fazeView(radi(100, 1000, [faza("tekst", "ceka", 600)]), 1060).ostalo).toBe("još oko 11 min");
    expect(fazeView(radi(100, 1000, [faza("tekst", "ceka", null)]), 1060).ostalo).toBe("");
  });
  test("tekuća faza i pod-korak", () => {
    const v = fazeView(job({ command: "akordi", step: "melodija", korak_pocetak: 1000, phases: [faza("akordi", "radi", 100)] }), 1010);
    expect(v.tekuca).toMatchObject({ naziv: "Ritam, akordi i tonalitet", pod: "melodija vokala" });
    expect(v.tekuca?.opis).toContain("akorde");
  });
  test("stari posao bez faza", () => {
    const v = fazeView(job({ steps: ["razdvajanje", "akordi"], command: "akordi", step: "akordi" }), 0);
    expect(v.faze.map((f) => [f.naziv, f.stanje])).toEqual([["Razdvajanje traka", "gotovo"], ["Akordi i tempo", "radi"]]);
  });
  test("gotovoRed", () => {
    const j = job({ state: "gotovo", phases: [faza("razdvajanje", "gotovo", 1, 400), faza("akordi", "gotovo", 1, 360)] });
    expect(gotovoRed(j)).toBe("Analizirano za 12:40.");
  });
});

test("faze posla Dodaj tekst", () => {
  const v = fazeView(job({ kind: "tekst", command: "rijeci", step: "rijeci", korak_pocetak: 1000,
    phases: [faza("rijeci", "radi", 60), faza("priprema", "ceka", 10)] }), 1010);
  expect(v.faze.map((f) => f.naziv)).toEqual(["Vremena riječi", "Akordi iznad riječi"]);
  expect(fazeView(job({ kind: "priprema", command: "priprema", phases: [faza("priprema", "radi", 10)] }), 1010).faze[0].naziv)
    .toBe("Priprema pregleda");
});
