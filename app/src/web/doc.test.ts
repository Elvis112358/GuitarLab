import { describe, expect, test } from "vitest";
import { hasLyrics, parseChords, usedChords } from "./doc";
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
