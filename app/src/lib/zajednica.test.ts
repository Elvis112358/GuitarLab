import { describe, expect, test } from "vitest";
import { filterItems, stanjeLabel, type StavkaZajednice } from "./zajednica";

const item = (id: number, o: Partial<StavkaZajednice> = {}): StavkaZajednice => ({
  version_id: id, naziv: `Pjesma ${id}`, izvodjac: "Bend", vlasnik: { ime: "Ana", trusted: false }, glasova: 0,
  youtube: "https://youtu.be/dQw4w9WgXcQ", youtube_naslov: null, revizija: 1, ispravki: 0, stanje: "novo",
  song_id_lokalno: null, audio: false, ...o,
});
const all = { trusted: false, minGlasova: 0, samoMoje: false, samoIspravke: false, stanja: [] as string[] };

describe("filterItems", () => {
  const items = [item(3, { vlasnik: { ime: "Bo", trusted: true } }), item(1, { glasova: 4, ispravki: 2 }),
    item(2, { stanje: "uvezeno", song_id_lokalno: "training:Bend - Pjesma 2" }), item(4, { stanje: "odbaceno" })];
  test("bez filtera čuva redoslijed sa servera", () => {
    expect(filterItems(items, all).map((i) => i.version_id)).toEqual([3, 1, 2, 4]);
  });
  test("svaki filter", () => {
    expect(filterItems(items, { ...all, trusted: true }).map((i) => i.version_id)).toEqual([3]);
    expect(filterItems(items, { ...all, minGlasova: 2 }).map((i) => i.version_id)).toEqual([1]);
    expect(filterItems(items, { ...all, samoMoje: true }).map((i) => i.version_id)).toEqual([2]);
    expect(filterItems(items, { ...all, samoIspravke: true }).map((i) => i.version_id)).toEqual([1]);
    expect(filterItems(items, { ...all, stanja: ["novo", "uvezeno"] }).map((i) => i.version_id)).toEqual([3, 1, 2]);
  });
});

describe("stanjeLabel", () => {
  test("sva četiri stanja", () => {
    expect(stanjeLabel("novo")).toBe("Novo");
    expect(stanjeLabel("izmijenjeno")).toBe("Izmijenjeno");
    expect(stanjeLabel("uvezeno")).toBe("Uvezeno");
    expect(stanjeLabel("odbaceno")).toBe("Odbačeno");
  });
});
