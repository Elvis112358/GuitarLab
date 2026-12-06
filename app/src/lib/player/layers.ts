// Slojevi vrata i taba na jednom mjestu: prekidač, vrat, tab i fokus čitaju odavde. Novi sloj (npr. „Gitara“ iz
// polifonog modela ili bas gitara s 4 žice) je nova stavka ovdje plus izvor nota u layerNotes.
import type { Layer, Note, PlayerData } from "../types";

export interface LayerDef { id: Layer; naziv: string; boja: string | null; nema: string }

export const LAYERS: readonly LayerDef[] = [
  { id: "akordi", naziv: "Akordi", boja: null, nema: "" },
  { id: "melodija", naziv: "Melodija", boja: "#FF8A3D", nema: "Analiza nema melodiju za ovu pjesmu." },
  { id: "bas", naziv: "Bas", boja: "#4FC3D9", nema: "Analiza nema bas za ovu pjesmu." },
];

export const layerDef = (id: Layer): LayerDef => LAYERS.find((l) => l.id === id) ?? LAYERS[0];

export function layerNotes(layer: Layer, data: Pick<PlayerData, "notes" | "bass">): Note[] {
  if (layer === "melodija") return data.notes;
  if (layer === "bas") return data.bass;
  return [];
}

export function layerEmpty(layer: Layer, data: PlayerData): string | null {
  if (layer === "akordi" || layerNotes(layer, data).length) return null;
  return data.analiza ? layerDef(layer).nema : "Pjesma još nije analizirana.";
}
