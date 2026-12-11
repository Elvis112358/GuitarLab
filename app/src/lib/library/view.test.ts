import { describe, expect, test } from "vitest";
import type { Job, SongState } from "../types";
import { activeJob, fold, groupBySource, jobLabel, keyName, pollDelay, stepStates } from "./view";

const song = (id: string, title: string, artist: string, source = "training", posao: Job | null = null): SongState => ({
  id, title, artist, source, source_name: source === "training" ? "Trening" : "Batch 2", akordi: "nacrt", trake: "nema",
  guitar_share: null, guitar_model: null, key: null, tempo: null, chords: [], posao,
});
const job = (over: Partial<Job>): Job => ({
  id: "p1", song_id: "x", kind: "analiza", lane: "teski", steps: ["razdvajanje", "akordi"], state: "radi",
  command: "razdvajanje", step: "razdvajanje", progress: 0, error: null, ...over,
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
