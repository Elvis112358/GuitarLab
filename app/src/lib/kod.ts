// Admin: traka kad je na GitHubu noviji kod (GET /api/admin/kod, desktop/kod.py).
import type { KodStanje } from "./types";

function izmjene(n: number): string {
  const d = n % 10, s = n % 100;
  if (d === 1 && s !== 11) return `je ${n} nova izmjena`;
  if (d >= 2 && d <= 4 && (s < 12 || s > 14)) return `su ${n} nove izmjene`;
  return `je ${n} novih izmjena`;
}

/** Traka samo kad na GitHubu ima novijeg koda (ili folder nije repo); grana i lokalni commitovi sami po sebi nisu problem. */
export function kodPoruka(s: KodStanje): { tekst: string; dugme: boolean } | null {
  if (s.grana !== null && s.iza <= 0) return null;
  if (s.moze_povuci) return { tekst: `Na GitHubu ${izmjene(s.iza)} koda`, dugme: true };
  if (s.poruka) return { tekst: s.poruka, dugme: false };
  return null;
}
