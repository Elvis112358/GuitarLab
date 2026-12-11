import { describe, expect, test } from "vitest";
import type { AnalizaInfo } from "../types";
import { genitiv, lokativ, mozeUrediti, naziv, opisAnalize, porukaPreuzeto, sljedeci, upozorenje } from "./analize";

const a = (x: Partial<AnalizaInfo>): AnalizaInfo =>
  ({ nivo: "duboka", datum: "2026-12-11T10:00:00", model: "v4", dodaci: [], startna: false, ...x });

describe("analize", () => {
  test("padeži", () => {
    expect(naziv("korisnicka")).toBe("Korisnička");
    expect(lokativ("duboka")).toBe("Dubokoj");
    expect(lokativ("korisnicka")).toBe("Korisničkoj");
    expect(genitiv("korisnicka")).toBe("Korisničke");
    expect(genitiv("brza")).toBe("Brze");
  });
  test("opis: startna", () => {
    expect(opisAnalize(a({ startna: true }), "duboka")).toBe("tvoji akordi · zadana");
    expect(opisAnalize(a({ startna: true }), "brza")).toBe("tvoji akordi");
  });
  test("opis: datum, model, dodaci", () => {
    expect(opisAnalize(a({ nivo: "brza", dodaci: ["vokali"] }), "duboka")).toBe("11.12. · model v4 · + glavni vokal");
    expect(opisAnalize(a({ nivo: "brza", dodaci: ["klavir", "gitare", "becruily"] }), null))
      .toBe("11.12. · model v4 · + SW klavir · + note gitara · + becruily");
    expect(opisAnalize(a({ nivo: "brza", datum: "", model: "" }), null)).toBe("");
  });
  test("može urediti samo na startnoj", () => {
    expect(mozeUrediti("brza", "duboka")).toBe(false);
    expect(mozeUrediti("brza", null)).toBe(true);
    expect(mozeUrediti("duboka", "duboka")).toBe(true);
    expect(mozeUrediti(null, null)).toBe(true);
  });
  test("poruka o preuzetom", () => {
    expect(porukaPreuzeto("brza", [{ sta: "note gitara", iz: "duboka" }, { sta: "glavni vokal", iz: "duboka" }]))
      .toBe("Brza nema note gitara ni glavni vokal: uzeti su iz Duboke.");
    expect(porukaPreuzeto("brza", [{ sta: "note gitara", iz: "duboka" }])).toBe("Brza nema note gitara: uzete su iz Duboke.");
    expect(porukaPreuzeto("brza", [{ sta: "note gitara", iz: "srednja" }, { sta: "glavni vokal", iz: "duboka" }]))
      .toBe("Brza nema note gitara: uzete su iz Srednje. Brza nema glavni vokal: uzet je iz Duboke.");
    expect(porukaPreuzeto("brza", [])).toBeNull();
  });
  test("strelice kruže", () => {
    expect(sljedeci(0, -1, 3)).toBe(2);
    expect(sljedeci(2, 1, 3)).toBe(0);
    expect(sljedeci(1, 1, 3)).toBe(2);
  });
  test("upozorenje", () => {
    expect(upozorenje("duboka", "brza")).toBe(
      "Akordi iz Duboke s tvojim ispravkama zamijenit će se akordima iz Brze. Stara verzija ostaje u istoriji (.arhiva i git).");
  });
});
