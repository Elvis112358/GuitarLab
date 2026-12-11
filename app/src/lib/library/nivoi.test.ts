import { describe, expect, test } from "vitest";
import { NIVOI, loadNivo, nivoPosla, oko, saveNivo } from "./nivoi";

function store(): Storage {
  const m = new Map<string, string>();
  return {
    getItem: (k: string) => m.get(k) ?? null, setItem: (k: string, v: string) => void m.set(k, v),
    removeItem: (k: string) => void m.delete(k), clear: () => m.clear(), key: () => null, get length() { return m.size; },
  } as Storage;
}

describe("nivoi", () => {
  test("četiri nivoa redom", () => expect(NIVOI.map((n) => n.id)).toEqual(["brza", "srednja", "duboka", "korisnicka"]));
  test("korisnička: tooltip", () => expect(NIVOI[3]).toEqual({ id: "korisnicka", naziv: "Korisnička", opis: "Isto što dobija korisnik: Demucs trake i akordi s modelom koji korisnici imaju (sada v4), bez nota gitara." }));
  test("prazno je srednja", () => expect(loadNivo(store())).toBe("srednja"));
  test("pamti izbor", () => {
    const s = store();
    saveNivo(s, "duboka");
    expect(loadNivo(s)).toBe("duboka");
  });
  test("smeće je srednja", () => {
    const s = store();
    s.setItem("guitarlab.nivo", "xyz");
    expect(loadNivo(s)).toBe("srednja");
  });
  test("oko", () => {
    expect(oko(null)).toBe("");
    expect(oko(30)).toBe("1 min");
    expect(oko(780)).toBe("13 min");
    expect(oko(6000)).toBe("1 h 40 min");
  });
});

describe("nivoPosla", () => {
  test("admin analiza uzima zapamćeni nivo", () => {
    const s = store();
    saveNivo(s, "brza");
    expect(nivoPosla("analiza", true, s)).toBe("brza");
  });
  test("korisnik i ostali poslovi nemaju nivo", () => {
    const s = store();
    saveNivo(s, "duboka");
    expect(nivoPosla("analiza", false, s)).toBeUndefined();
    expect(nivoPosla("gitare", true, s)).toBeUndefined();
  });
});
