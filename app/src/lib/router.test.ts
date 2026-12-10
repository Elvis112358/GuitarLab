import { describe, expect, test } from "vitest";
import { href, parseHash, historyMove } from "./router";

describe("router", () => {
  test("player route decodes the song id", () => {
    expect(parseHash("#/pjesma/training%3ASmak%20-%20Ljudi")).toEqual({ name: "player", id: "training:Smak - Ljudi" });
  });
  test("href and parseHash are inverse for unusual names", () => {
    for (const id of ["batch2:Bijelo Dugme - Đurđevdan", "batch2:Queen - You Don't Fool Me", "moje:A/B #1 ?x"]) {
      expect(parseHash(href({ name: "player", id }))).toEqual({ name: "player", id });
      expect(parseHash(href({ name: "editor", id }))).toEqual({ name: "editor", id });
    }
  });
  test("unknown or empty hash is the library", () => {
    expect(parseHash("#/bla")).toEqual({ name: "biblioteka" });
    expect(parseHash("")).toEqual({ name: "biblioteka" });
    expect(href({ name: "biblioteka" })).toBe("#/");
  });
  test("Iz zajednice ima svoju rutu", () => {
    expect(parseHash("#/zajednica")).toEqual({ name: "zajednica" });
    expect(href({ name: "zajednica" })).toBe("#/zajednica");
  });
  test("broken percent encoding falls back to the library", () => {
    expect(parseHash("#/pjesma/%E0%A4%A")).toEqual({ name: "biblioteka" });
  });
});

describe("historyMove (Nazad/Naprijed u prozoru programa, gdje nema dugmadi preglednika)", () => {
  test("Alt+strelice i bočna dugmad miša", () => {
    expect(historyMove({ type: "keydown", altKey: true, key: "ArrowLeft" })).toBe(-1);
    expect(historyMove({ type: "keydown", altKey: true, key: "ArrowRight" })).toBe(1);
    expect(historyMove({ type: "mouseup", button: 3 })).toBe(-1);
    expect(historyMove({ type: "mouseup", button: 4 })).toBe(1);
  });

  test("ostalo ne dira istoriju", () => {
    expect(historyMove({ type: "keydown", altKey: false, key: "ArrowLeft" })).toBe(0);
    expect(historyMove({ type: "keydown", altKey: true, key: "a" })).toBe(0);
    expect(historyMove({ type: "mouseup", button: 0 })).toBe(0);
  });
});

describe("router: vrijeme i pogled (Ispravi ovdje / Nazad u player)", () => {
  test("editor s vremenom i pogledom", () => {
    expect(parseHash("#/pjesma/a%3Ab/uredi?t=12.34&pogled=uz")).toEqual({ name: "editor", id: "a:b", t: 12.3, pogled: "uz" });
    expect(parseHash("#/pjesma/a%3Ab?t=65")).toEqual({ name: "player", id: "a:b", t: 65 });
  });
  test("href i parseHash su obrnuti i s vremenom", () => {
    const r = { name: "editor" as const, id: "batch2:A/B #1 ?x", t: 7.5, pogled: "uz" as const };
    expect(parseHash(href(r))).toEqual(r);
    expect(parseHash(href({ name: "player", id: "x", t: 3.04 }))).toEqual({ name: "player", id: "x", t: 3 });
  });
  test("neispravno vrijeme i nepoznat pogled se izostave", () => {
    expect(parseHash("#/pjesma/x/uredi?t=abc&pogled=bla")).toEqual({ name: "editor", id: "x" });
    expect(parseHash("#/pjesma/x?t=-4")).toEqual({ name: "player", id: "x" });
    expect(href({ name: "player", id: "x", t: Number.NaN })).toBe("#/pjesma/x");
  });
});
