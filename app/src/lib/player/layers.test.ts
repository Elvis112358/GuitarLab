import { expect, test } from "vitest";
import type { PlayerData } from "../types";
import { LAYERS, isDim, layerDef, layerEmpty, layerNotes, layerThreshold, visibleLayers } from "./layers";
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

const n = { s: 0, e: 1, p: 40, gp: 52, str: 0, fret: 12, c: 1 };
const data = (over: Partial<PlayerData>) =>
  ({ notes: [], lead: [], bass: [], analiza: true, nesigurno: { vokal: 0, lead: 0.5 }, ...over }) as unknown as PlayerData;

test("slojevi su na jednom mjestu", () => {
  expect(LAYERS.map((l) => l.id)).toEqual(["akordi", "vokal", "lead", "bas"]);
  expect(LAYERS.map((l) => l.naziv)).toEqual(["Akordi", "Vokal", "Lead gitara", "Bas"]);
  expect(layerDef("bas").boja).toBe("#4FC3D9");
  expect(layerDef("vokal").boja).toBe("#FF8A3D");
  expect(layerDef("lead").boja).toBe("#E8C547");
  expect(layerDef("akordi").boja).toBeNull();
});

test("layerNotes", () => {
  const d = data({ notes: [n], lead: [{ ...n, s: 1 }], bass: [{ ...n, s: 2 }] });
  expect(layerNotes("bas", d)).toBe(d.bass);
  expect(layerNotes("vokal", d)).toBe(d.notes);
  expect(layerNotes("lead", d)).toBe(d.lead);
  expect(layerNotes("gp", d)).toEqual([]);
  const g = data({ gp: [{ naziv: "Solo", uloga: "lead", notes: [n] }, { naziv: "Bas", uloga: "bas", notes: [] }] });
  expect(layerNotes("gp", g, 0)).toEqual([n]);
  expect(layerNotes("gp", g, 1)).toEqual([]);
  expect(layerNotes("gp", g, 5)).toEqual([n]);
  expect(layerNotes("akordi", d)).toEqual([]);
});

test("layerEmpty", () => {
  expect(layerEmpty("akordi", data({}))).toBeNull();
  expect(layerEmpty("vokal", data({ notes: [n] }))).toBeNull();
  expect(layerEmpty("vokal", data({}))).toBe("Analiza nema melodiju vokala za ovu pjesmu.");
  expect(layerEmpty("lead", data({}))).toBe("Note gitare nisu izračunate za ovu pjesmu.");
  expect(layerEmpty("lead", data({ lead: [n] }))).toBeNull();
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


test("pamćenje: stara Melodija postaje Vokal, GP se ne pamti", () => {
  const st = memStorage();
  st.setItem("guitarlab.vrat", JSON.stringify({ layer: "melodija", hidden: false }));
  expect(loadView(st)).toEqual({ layer: "vokal", hidden: false });
  st.setItem("guitarlab.vrat", JSON.stringify({ layer: "gp", hidden: true }));
  expect(loadView(st)).toEqual({ layer: "akordi", hidden: true });
  saveView({ layer: "lead", hidden: false }, st);
  expect(loadView(st).layer).toBe("lead");
});

test("visibleLayers: GP samo kad ga podaci imaju (admin)", () => {
  expect(visibleLayers(data({})).map((l) => l.id)).toEqual(["akordi", "vokal", "lead", "bas"]);
  const g = data({ gp: [{ naziv: "Solo", uloga: "lead", notes: [n] }] });
  expect(visibleLayers(g).map((l) => l.id)).toEqual(["akordi", "vokal", "lead", "bas", "gp"]);
  expect(visibleLayers(g)[4].naziv).toBe("GP (referenca)");
});

test("prigušivanje po sloju", () => {
  const d = data({ nesigurno: { vokal: 0.2, lead: 0.5 } });
  expect(layerThreshold("lead", d)).toBe(0.5);
  expect(layerThreshold("vokal", d)).toBe(0.2);
  expect(layerThreshold("bas", d)).toBe(0);
  expect(isDim({ ...n, c: 0.3 }, "lead", d)).toBe(true);
  expect(isDim({ ...n, c: 0.7 }, "lead", d)).toBe(false);
  expect(isDim({ ...n, c: 0.3 }, "vokal", d)).toBe(false);
  expect(isDim({ ...n, c: 0.01 }, "bas", d)).toBe(false);
  expect(isDim({ ...n, c: 0.01 }, "gp", d)).toBe(false);
  expect(layerThreshold("lead", data({ nesigurno: undefined }))).toBe(0);
});
