import { describe, expect, test } from "vitest";
import { barExists, hasLyrics, parseChords, usedChords, youtubeLabel } from "./doc";
import type { VersionDoc } from "./types";

const doc: VersionDoc = {
  format: 1, tonalitet: "Am", dijelovi: [
    { naziv: "Uvod", instrumental: true, taktovi: [{ akordi: ["Am", "N"], tekst: "" }, { akordi: ["C", "Am"], tekst: "" }] },
    { naziv: "Strofa", instrumental: false, taktovi: [{ akordi: ["G"], tekst: "riječi" }] },
  ],
};

describe("dokument verzije", () => {
  test("usedChords: redom, bez ponavljanja i bez N", () => {
    expect(usedChords(doc)).toEqual(["Am", "C", "G"]);
  });

  test("hasLyrics", () => {
    expect(hasLyrics(doc)).toBe(true);
    expect(hasLyrics({ ...doc, dijelovi: [doc.dijelovi[0]] })).toBe(false);
  });

  test("parseChords: unos prijedloga", () => {
    expect(parseChords(" Em  G7 ")).toEqual(["Em", "G7"]);
    expect(parseChords("Em, G")).toEqual(["Em", "G"]);
    expect(parseChords("")).toBeNull();
    expect(parseChords("A B C D E F G A B")).toBeNull();  // najviše 8
    expect(parseChords("Ovojepredugakoakord")).toBeNull();
  });
});

describe("barExists", () => {
  const d = { format: 1, tonalitet: null, dijelovi: [{ naziv: "A", instrumental: false, taktovi: [{ akordi: ["C"], tekst: "" }] }] };
  test("izabrani takt postoji u novoj reviziji", () => {
    expect(barExists(d, { dio: 0, takt: 0 })).toBe(true);
  });
  test("takt ili dio više ne postoji (nova revizija je kraća)", () => {
    expect(barExists(d, { dio: 0, takt: 3 })).toBe(false);
    expect(barExists(d, { dio: 2, takt: 0 })).toBe(false);
    expect(barExists(undefined, { dio: 0, takt: 0 })).toBe(false);
  });
});

describe("youtubeLabel", () => {
  test("naslov videa kad ga server zna, inače sam link, a bez linka ništa", () => {
    expect(youtubeLabel({ youtube: "https://youtu.be/dQw4w9WgXcQ", youtube_naslov: "Bajaga - Godine prolaze" }))
      .toBe("Bajaga - Godine prolaze");
    expect(youtubeLabel({ youtube: "https://youtu.be/dQw4w9WgXcQ", youtube_naslov: null })).toBe("https://youtu.be/dQw4w9WgXcQ");
    expect(youtubeLabel({ youtube: null, youtube_naslov: null })).toBeNull();
  });
});
