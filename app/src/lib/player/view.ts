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
    const layer = LAYERS.some((l) => l.id === v.layer) ? (v.layer as Layer) : DEFAULT.layer;
    return { layer, hidden: v.hidden === true };
  } catch {
    return { ...DEFAULT };
  }
}

export function saveView(v: NeckView, storage: Storage = localStorage): void {
  storage.setItem(KEY, JSON.stringify(v));
}
