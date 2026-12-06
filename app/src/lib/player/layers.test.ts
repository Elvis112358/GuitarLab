import { expect, test } from "vitest";
import type { PlayerData } from "../types";
import { LAYERS, layerDef, layerEmpty, layerNotes } from "./layers";
import { loadView, saveView } from "./view";

function memStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() { return m.size; },
    clear: () => m.clear(),
    getItem: (k) => m.get(k) ?? null,
    key: (i) => [...m.keys()][i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, String(v)),
  };
}

const n = { s: 0, e: 1, p: 40, gp: 52, str: 0, fret: 12 };
const data = (over: Partial<PlayerData>) => ({ notes: [], bass: [], analiza: true, ...over }) as unknown as PlayerData;

test("slojevi su na jednom mjestu", () => {
  expect(LAYERS.map((l) => l.id)).toEqual(["akordi", "melodija", "bas"]);
  expect(layerDef("bas").boja).toBe("#4FC3D9");
  expect(layerDef("melodija").boja).toBe("#FF8A3D");
  expect(layerDef("akordi").boja).toBeNull();
});

test("layerNotes", () => {
  const d = data({ notes: [n], bass: [{ ...n, s: 2 }] });
  expect(layerNotes("bas", d)).toBe(d.bass);
  expect(layerNotes("melodija", d)).toBe(d.notes);
  expect(layerNotes("akordi", d)).toEqual([]);
});

test("layerEmpty", () => {
  expect(layerEmpty("akordi", data({}))).toBeNull();
  expect(layerEmpty("melodija", data({ notes: [n] }))).toBeNull();
  expect(layerEmpty("melodija", data({}))).toBe("Analiza nema melodiju za ovu pjesmu.");
  expect(layerEmpty("bas", data({}))).toBe("Analiza nema bas za ovu pjesmu.");
  expect(layerEmpty("bas", data({ analiza: false }))).toBe("Pjesma još nije analizirana.");
});

test("pamćenje sloja i sakrivenog vrata", () => {
  const st = memStorage();
  expect(loadView(st)).toEqual({ layer: "akordi", hidden: false });
  saveView({ layer: "bas", hidden: true }, st);
  expect(loadView(st)).toEqual({ layer: "bas", hidden: true });
  st.setItem("guitarlab.vrat", "{pokvaren");
  expect(loadView(st)).toEqual({ layer: "akordi", hidden: false });
  st.setItem("guitarlab.vrat", JSON.stringify({ layer: "gitara", hidden: true }));
  expect(loadView(st)).toEqual({ layer: "akordi", hidden: true });
});
