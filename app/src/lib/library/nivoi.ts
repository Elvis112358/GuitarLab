// Nivoi analize (admin): nazivi, rečenice za tooltip, zapamćeni izbor i „oko N min“.
import type { Nivo } from "../types";

export const NIVOI: { id: Nivo; naziv: string; opis: string }[] = [
  { id: "brza", naziv: "Brza", opis: "Trake (Demucs), pa akordi, tempo i tonalitet. Vrat ima Vokal i Bas, bez Lead i Ritam gitare." },
  { id: "srednja", naziv: "Srednja", opis: "Brza i note gitara za Lead i Ritam. Glavni vokal, klavir i becruily se dodaju kasnije iz playera." },
  { id: "duboka", naziv: "Duboka", opis: "Sve: becruily gitara, glavni i prateći vokal, SW klavir, note gitara, akordi i tekst ako postoji." },
  { id: "korisnicka", naziv: "Korisnička", opis: "Isto što dobija korisnik: Demucs trake i akordi s modelom koji korisnici imaju (sada v4), bez nota gitara." },
];

const KEY = "guitarlab.nivo";
export const ZADANI: Nivo = "srednja";

export function loadNivo(st: Storage): Nivo {
  let v: string | null = null;
  try { v = st.getItem(KEY); } catch { /* zabranjen storage: zadani nivo */ }
  return NIVOI.some((n) => n.id === v) ? (v as Nivo) : ZADANI;
}

export function saveNivo(st: Storage, n: Nivo): void {
  try { st.setItem(KEY, n); } catch { /* izbor se samo ne pamti */ }
}

/** Nivo za posao iz playera: admin analiza uzima nivo zapamćen uz drop zonu; ostali poslovi i korisnik ga nemaju. */
export function nivoPosla(vrsta: string, admin: boolean, st: Storage): Nivo | undefined {
  return admin && vrsta === "analiza" ? loadNivo(st) : undefined;
}

export function oko(sekunde: number | null): string {
  if (sekunde === null || !Number.isFinite(sekunde)) return "";
  const m = Math.max(1, Math.round(sekunde / 60));
  if (m < 60) return `${m} min`;
  const h = Math.floor(m / 60), r = m % 60;
  return r ? `${h} h ${r} min` : `${h} h`;
}
