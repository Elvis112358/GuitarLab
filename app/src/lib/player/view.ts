// Izbor sloja i sakriven vrat, za sve pjesme zajedno (kao mikser, u localStorage).
import type { Layer } from "../types";
import { LAYERS } from "./layers";

export interface NeckView { layer: Layer; hidden: boolean }

const KEY = "guitarlab.vrat";
const DEFAULT: NeckView = { layer: "akordi", hidden: false };

export function loadView(storage: Storage = localStorage): NeckView {
  try {
    const v = JSON.parse(storage.getItem(KEY) ?? "null");
    if (!v || typeof v !== "object") return { ...DEFAULT };
    const saved = v.layer === "melodija" ? "vokal" : v.layer; // sloj Melodija je od faze 11 B Vokal
    const layer = LAYERS.some((l) => l.id === saved) ? (saved as Layer) : DEFAULT.layer;
    return { layer, hidden: v.hidden === true };
  } catch {
    return { ...DEFAULT };
  }
}

export function saveView(v: NeckView, storage: Storage = localStorage): void {
  storage.setItem(KEY, JSON.stringify(v));
}

// Izvor gitara (Stereo / Note) po pjesmi; samo admin ima više izvora.
const sourceKey = (songId: string) => `guitarlab.gitare.${songId}`;

export function loadSource(songId: string, storage: Storage = localStorage): string | null {
  try {
    return storage.getItem(sourceKey(songId));
  } catch {
    return null;
  }
}

export function saveSource(songId: string, izvor: string, storage: Storage = localStorage): void {
  storage.setItem(sourceKey(songId), izvor);
}
