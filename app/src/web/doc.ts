// Dokument verzije (dijelovi → taktovi s akordima i tekstom) za prikaz i prijedloge.
import type { VersionDoc } from "./types";

export function usedChords(doc: VersionDoc): string[] {
  const out: string[] = [];
  for (const p of doc.dijelovi) for (const t of p.taktovi) for (const c of t.akordi) {
    if (c !== "N" && !out.includes(c)) out.push(c);
  }
  return out;
}

export function hasLyrics(doc: VersionDoc): boolean {
  return doc.dijelovi.some((p) => p.taktovi.some((t) => t.tekst.trim() !== ""));
}

/** Akordi iz unosa prijedloga („Em G7“ ili „Em, G“); null ako nije ispravno (1–8 oznaka do 12 znakova). */
export function parseChords(text: string): string[] | null {
  const parts = text.split(/[\s,]+/).filter(Boolean);
  if (!parts.length || parts.length > 8 || parts.some((p) => p.length > 12)) return null;
  return parts;
}

/** Izabrani takt još postoji (poslije nove revizije dio može biti kraći). */
export function barExists(doc: VersionDoc | undefined, sel: { dio: number; takt: number }): boolean {
  return !!doc?.dijelovi[sel.dio]?.taktovi[sel.takt];
}

/** Tekst linka na snimak: naslov videa (provjeren na serveru) ili sam link; bez linka null. */
export function youtubeLabel(v: { youtube: string | null; youtube_naslov?: string | null }): string | null {
  return v.youtube ? v.youtube_naslov || v.youtube : null;
}
