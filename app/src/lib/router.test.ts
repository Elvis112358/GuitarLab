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
