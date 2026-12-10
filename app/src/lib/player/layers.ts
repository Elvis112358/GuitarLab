// Slojevi vrata i taba na jednom mjestu: prekidač, vrat, tab i fokus čitaju odavde. Novi sloj je nova stavka ovdje
// plus izvor nota u layerNotes. GP (referenca) postoji samo u admin programu i samo kad je GP poravnat sa snimkom.
import type { GuitarLayer, Layer, Note, PlayerData } from "../types";

export interface LayerDef { id: Layer; naziv: string; boja: string | null; nema: string }

export const LAYERS: readonly LayerDef[] = [
  { id: "akordi", naziv: "Akordi", boja: null, nema: "" },
  { id: "vokal", naziv: "Vokal", boja: "#FF8A3D", nema: "Analiza nema melodiju vokala za ovu pjesmu." },
  { id: "lead", naziv: "Lead gitara", boja: "#E8C547", nema: "Note gitare nisu izračunate za ovu pjesmu." },
  { id: "ritam", naziv: "Ritam gitara", boja: "#9CCB7A", nema: "Note gitare nisu izračunate za ovu pjesmu." },
  { id: "bas", naziv: "Bas", boja: "#4FC3D9", nema: "Analiza nema bas za ovu pjesmu." },
];

export const GP_LAYER: LayerDef = { id: "gp", naziv: "GP (referenca)", boja: "var(--muted)", nema: "GP traka nema nota." };

export const layerDef = (id: Layer): LayerDef =>
  id === "gp" ? GP_LAYER : (LAYERS.find((l) => l.id === id) ?? LAYERS[0]);

/** Slojevi u prekidaču s nazivima gitara iz izvora (npr. „Ritam gitara (lijevo)“). */
export function namedLayers(data: Pick<PlayerData, "gp" | "gitare">, izvor: string | null): LayerDef[] {
  return visibleLayers(data).map((l) => ({ ...l, naziv: layerName(l.id, data, izvor) }));
}

/** Slojevi u prekidaču: GP samo kad ga podaci imaju (admin, uspjelo poravnanje). */
export function visibleLayers(data: Pick<PlayerData, "gp">): LayerDef[] {
  return data.gp?.length ? [...LAYERS, GP_LAYER] : [...LAYERS];
}

export const STARA = "Stara analiza: obje gitare zajedno, analiziraj ponovo";

type GuitarData = Pick<PlayerData, "gitare">;

/** Izvor gitara koji se prikazuje: zapamćen ako postoji, inače zadani; null kad analiza nema izvore. */
export function pickSource(data: GuitarData, saved: string | null, allowed?: readonly string[]): string | null {
  const g = data.gitare;
  if (!g) return null;
  const ok = (s: string | null): s is string => !!s && s in g.izvori && (!allowed || allowed.includes(s));
  return ok(saved) ? saved : ok(g.zadano) ? g.zadano : (Object.keys(g.izvori).find(ok) ?? null);
}

/** Izvori čije trake postoje među učitanim trakama (bez traka: svi, note se vide i bez zvuka po trakama). */
export function usableSources(data: GuitarData, loaded: readonly string[]): string[] {
  const g = data.gitare;
  if (!g) return [];
  return Object.keys(g.izvori).filter((s) => !loaded.length || g.izvori[s].slojevi.every((l) => loaded.includes(l.traka)));
}

function guitarLayer(data: GuitarData, id: Layer, izvor: string | null): GuitarLayer | undefined {
  const src = pickSource(data, izvor);
  return src ? data.gitare!.izvori[src].slojevi.find((l) => l.id === id) : undefined;
}

export function layerName(layer: Layer, data: GuitarData, izvor: string | null): string {
  return guitarLayer(data, layer, izvor)?.naziv ?? layerDef(layer).naziv;
}

/** Gitarske trake u mikseru za izvor: jedna (guitar) za podjelu nota, lijeva i desna za stereo. */
export function guitarTracks(data: GuitarData, izvor: string | null): string[] {
  const src = pickSource(data, izvor);
  if (!src) return ["guitar"];
  return [...new Set(data.gitare!.izvori[src].slojevi.map((l) => l.traka))].sort();
}

export function layerNotes(layer: Layer, data: Pick<PlayerData, "notes" | "lead" | "ritam" | "bass" | "gp" | "gitare">,
  gpTrack = 0, izvor: string | null = null): Note[] {
  if (layer === "vokal") return data.notes;
  if (layer === "lead" || layer === "ritam") {
    if (data.gitare) return guitarLayer(data, layer, izvor)?.notes ?? [];
    return (layer === "lead" ? data.lead : data.ritam) ?? [];
  }
  if (layer === "bas") return data.bass;
  if (layer === "gp") {
    const gp = data.gp ?? [];
    return (gp[gpTrack] ?? gp[0])?.notes ?? [];
  }
  return [];
}

export function layerEmpty(layer: Layer, data: PlayerData, gpTrack = 0, izvor: string | null = null): string | null {
  if (layer === "akordi" || layerNotes(layer, data, gpTrack, izvor).length) return null;
  if (layer === "ritam" && data.stara_gitara) return STARA;
  if ((layer === "lead" || layer === "ritam") && data.gitare)
    return `Analiza nije našla ${layer === "lead" ? "lead" : "ritam"} gitaru u ovoj pjesmi.`;
  return data.analiza || layer === "gp" ? layerDef(layer).nema : "Pjesma još nije analizirana.";
}

/** Granica sigurnosti ispod koje se nota prigušuje; posebna po sloju (analysis.json), bas i GP se ne prigušuju. */
export function layerThreshold(layer: Layer, data: Pick<PlayerData, "nesigurno">): number {
  if (layer === "vokal") return data.nesigurno?.vokal ?? 0;
  if (layer === "lead") return data.nesigurno?.lead ?? 0;
  if (layer === "ritam") return data.nesigurno?.ritam ?? data.nesigurno?.lead ?? 0;
  return 0;
}

export const isDim = (n: Note, layer: Layer, data: Pick<PlayerData, "nesigurno">): boolean =>
  (n.c ?? 1) < layerThreshold(layer, data);
