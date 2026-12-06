import { describe, expect, test } from "vitest";
import { parseWebHash, webHref } from "./router";

describe("web rute", () => {
  test("parseWebHash", () => {
    expect(parseWebHash("")).toEqual({ name: "zajednica" });
    expect(parseWebHash("#/")).toEqual({ name: "zajednica" });
    expect(parseWebHash("#/pjesma/12")).toEqual({ name: "pjesma", id: 12 });
    expect(parseWebHash("#/verzija/7")).toEqual({ name: "verzija", id: 7 });
    expect(parseWebHash("#/moje")).toEqual({ name: "moje" });
    expect(parseWebHash("#/prijedlozi")).toEqual({ name: "prijedlozi" });
    expect(parseWebHash("#/prijava")).toEqual({ name: "prijava" });
    expect(parseWebHash("#/nalog")).toEqual({ name: "nalog" });
    expect(webHref({ name: "nalog" })).toBe("#/nalog");
    expect(parseWebHash("#/obavjestenja")).toEqual({ name: "obavjestenja" });
    expect(parseWebHash("#/povezi-program?port=47800")).toEqual({ name: "povezi", port: 47800 });
    expect(parseWebHash("#/nesto")).toEqual({ name: "zajednica" });
    expect(parseWebHash("#/verzija/abc")).toEqual({ name: "zajednica" });
  });

  test("port programa mora biti 1024–65535", () => {
    expect(parseWebHash("#/povezi-program")).toEqual({ name: "povezi", port: null });
    expect(parseWebHash("#/povezi-program?port=80")).toEqual({ name: "povezi", port: null });
    expect(parseWebHash("#/povezi-program?port=99999")).toEqual({ name: "povezi", port: null });
    expect(parseWebHash("#/povezi-program?port=47800@evil.example")).toEqual({ name: "povezi", port: null });
  });

  test("webHref", () => {
    expect(webHref({ name: "verzija", id: 7 })).toBe("#/verzija/7");
    expect(webHref({ name: "zajednica" })).toBe("#/");
    expect(webHref({ name: "povezi", port: 47800 })).toBe("#/povezi-program?port=47800");
  });
});
