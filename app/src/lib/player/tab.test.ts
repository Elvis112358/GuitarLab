import { expect, test } from "vitest";
import { tabItems, tabPage, ZOOMS } from "./tab";

const chords = [{ c: "Am", s: 0, e: 2, sec: 0, flag: false, confirmed: true }, { c: "E", s: 2, e: 3, sec: 0, flag: true, confirmed: true }];
const beats = [0, 0.5, 1, 1.5, 2, 2.5];

test("akordi: stupac na svaku drugu dobu, hvat Am", () => {
  const { items, labels } = tabItems("akordi", { chords, notes: [], beats }, 0, 3);
  expect([...new Set(items.map((i) => i.t))]).toEqual([0, 1, 2]);
  expect(items.filter((i) => i.t === 0).map((i) => [i.str, i.text])).toEqual([[1, "0"], [2, "2"], [3, "2"], [4, "1"], [5, "0"]]);
  expect(labels).toEqual([{ t: 0, text: "Am", flag: false }, { t: 2, text: "E", flag: true }]);
});

test("akordi bez udaraca: jedan stupac po akordu", () => {
  expect([...new Set(tabItems("akordi", { chords, notes: [], beats: [] }, 0, 3).items.map((i) => i.t))]).toEqual([0, 2]);
});

test("akordi: samo stupci u prozoru, akord bez hvata nema stupaca", () => {
  expect([...new Set(tabItems("akordi", { chords, notes: [], beats }, 0.5, 2).items.map((i) => i.t))]).toEqual([1]);
  const odd = [{ c: "Bdim", s: 0, e: 1, sec: 0, flag: false, confirmed: true }];
  const r = tabItems("akordi", { chords: odd, notes: [], beats }, 0, 3);
  expect(r.items).toEqual([]);
  expect(r.labels).toEqual([{ t: 0, text: "Bdim", flag: false }]);
});

test("bas: prag na početku note, samo u prozoru", () => {
  const bass = [{ s: 0.1, e: 0.4, p: 33, gp: 45, str: 1, fret: 0 }, { s: 5, e: 6, p: 35, gp: 47, str: 1, fret: 2 }];
  expect(tabItems("bas", { chords, notes: bass, beats }, 0, 3).items).toEqual([{ t: 0.1, str: 1, text: "0" }]);
});

test("vokal: dvije note u istom trenutku su dvije stavke", () => {
  const n = [{ s: 1, e: 2, p: 59, gp: 59, str: 3, fret: 4 }, { s: 1, e: 2, p: 64, gp: 64, str: 4, fret: 5 }];
  expect(tabItems("vokal", { chords, notes: n, beats }, 0, 3).items).toHaveLength(2);
});

test("tabPage i unazad", () => {
  expect(ZOOMS).toEqual([4, 8, 16]);
  expect(tabPage(9, 8)).toEqual({ t0: 0, t1: 24 });
  expect(tabPage(7.9, 8)).toEqual({ t0: -8, t1: 16 });
});


test("prigušene note nose dim, sigurne ne", () => {
  const lead = [{ s: 0.1, e: 0.4, p: 64, gp: 64, str: 5, fret: 0, c: 0.3 }, { s: 0.5, e: 0.9, p: 66, gp: 66, str: 5, fret: 2, c: 0.9 }];
  expect(tabItems("lead", { chords, notes: lead, beats, dimBelow: 0.5 }, 0, 3).items).toEqual([
    { t: 0.1, str: 5, text: "0", dim: true }, { t: 0.5, str: 5, text: "2" }]);
  expect(tabItems("lead", { chords, notes: lead, beats }, 0, 3).items.some((i) => i.dim)).toBe(false);
});
