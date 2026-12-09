import { describe, expect, it } from "vitest";
import { kodPoruka } from "./kod";
import type { KodStanje } from "./types";

const base: KodStanje = {
  grana: "main", commit: "abc1234", iza: 0, ispred: 0, cisto: true, moze_povuci: false, poruka: null,
};

describe("kodPoruka", () => {
  it("nema trake kad je kod najnoviji", () => {
    expect(kodPoruka(base)).toBeNull();
  });

  it("nudi povlačenje uz pravu množinu", () => {
    expect(kodPoruka({ ...base, iza: 1, moze_povuci: true })).toEqual({ tekst: "Na GitHubu je 1 nova izmjena koda", dugme: true });
    expect(kodPoruka({ ...base, iza: 3, moze_povuci: true })).toEqual({ tekst: "Na GitHubu su 3 nove izmjene koda", dugme: true });
    expect(kodPoruka({ ...base, iza: 5, moze_povuci: true })).toEqual({ tekst: "Na GitHubu je 5 novih izmjena koda", dugme: true });
    expect(kodPoruka({ ...base, iza: 21, moze_povuci: true })?.tekst).toBe("Na GitHubu je 21 nova izmjena koda");
    expect(kodPoruka({ ...base, iza: 12, moze_povuci: true })?.tekst).toBe("Na GitHubu je 12 novih izmjena koda");
  });

  it("bez dugmeta kad se ne smije povući", () => {
    const poruka = "Repo ima lokalne izmjene, kod nije povučen";
    expect(kodPoruka({ ...base, iza: 2, cisto: false, poruka })).toEqual({ tekst: poruka, dugme: false });
  });

  it("šuti kad na GitHubu nema ničeg novog, ma na kojoj grani bio", () => {
    expect(kodPoruka({ ...base, grana: "faza10", poruka: "Na GitHubu je noviji kod, ali repo je na grani faza10" })).toBeNull();
    expect(kodPoruka({ ...base, ispred: 15, poruka: "nije poslano" })).toBeNull();
  });

  it("javlja kad folder nije git repozitorij", () => {
    const poruka = "Folder programa nije git repozitorij ili git nije instaliran";
    expect(kodPoruka({ ...base, grana: null, poruka })).toEqual({ tekst: poruka, dugme: false });
  });
});
