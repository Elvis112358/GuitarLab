import { describe, expect, test } from "vitest";
import { href, parseHash } from "./router";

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
