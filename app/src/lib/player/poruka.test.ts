import { describe, expect, it } from "vitest";
import { noticeIcon, noticeText } from "./poruka";
import type { WordsNotice } from "../types";

const v = "2026-12-10T18:40:00";
const n = (x: Partial<WordsNotice>): WordsNotice => ({ vrsta: "rijeci", verzija: v, vraceno: 0, procjena: 0, ...x });
const END = " Oštećeni fajl je sačuvan u arhivi pjesme.";

describe("poruka o vremenima riječi", () => {
  it("fajl", () =>
    expect(noticeText(n({ vrsta: "fajl" }))).toBe("Vremena riječi su bila oštećena, pa je vraćena verzija od 10.12. u 18:40." + END));
  it("riječi, jedna vraćena i jedna procjena (tekst s platna)", () =>
    expect(noticeText(n({ vraceno: 1, procjena: 1 }))).toBe(
      "Za 2 riječi vremena nisu bila ispravna: 1 je vraćena iz verzije od 10.12. u 18:40, a 1 se procjenjuje iz akorada." + END));
  it("riječi, samo procjena", () =>
    expect(noticeText(n({ verzija: null, procjena: 3 }))).toBe(
      "Za 3 riječi vremena nisu bila ispravna: 3 se procjenjuju iz akorada." + END));
  it("jedna riječ, vraćena", () =>
    expect(noticeText(n({ vraceno: 1 }))).toBe(
      "Za 1 riječ vrijeme nije bilo ispravno: 1 je vraćena iz verzije od 10.12. u 18:40." + END));
  it("glagol po broju", () => {
    expect(noticeText(n({ vraceno: 5 }))).toContain("5 je vraćeno iz verzije");
    expect(noticeText(n({ vraceno: 12 }))).toContain("12 je vraćeno iz verzije");
    expect(noticeText(n({ vraceno: 22 }))).toContain("22 su vraćene iz verzije");
    expect(noticeText(n({ vraceno: 21 }))).toContain("21 je vraćena iz verzije");
    expect(noticeText(n({ procjena: 14 }))).toContain("14 se procjenjuje iz akorada");
    expect(noticeText(n({ procjena: 24 }))).toContain("24 se procjenjuju iz akorada");
  });
  it("nema", () =>
    expect(noticeText(n({ vrsta: "nema", verzija: null }))).toBe(
      "Vremena riječi su oštećena, a starija verzija ne postoji, pa se tekst procjenjuje iz akorada." + END));
  it("datum bez vodeće nule u danu i mjesecu", () =>
    expect(noticeText(n({ vrsta: "fajl", verzija: "2026-01-05T09:05:00" }))).toContain("verzija od 5.1. u 09:05."));
  it("ikona", () => {
    expect(noticeIcon(n({ vrsta: "fajl" }))).toBe("history");
    expect(noticeIcon(n({}))).toBe("history");
    expect(noticeIcon(n({ vrsta: "nema" }))).toBe("info");
  });
});
