// Obavještenje (server notify(...)) kao tekst i link za prikaz.
import type { Obavjestenje } from "./types";

const ver = (v: unknown) => (typeof v === "number" && Number.isInteger(v) ? `#/verzija/${v}` : null);
const who = (v: unknown) => (typeof v === "string" && v ? v : "Neko");

export function notifView(n: Obavjestenje): { tekst: string; link: string | null } {
  const p = n.podaci ?? {};
  switch (n.vrsta) {
    case "prijedlog": return { tekst: `Novi prijedlog akorada: ${who(p.od)}`, link: ver(p.verzija) };
    case "prijedlog_usvojen": return { tekst: "Tvoj prijedlog je usvojen", link: ver(p.verzija) };
    case "prijedlog_odbijen": return { tekst: "Tvoj prijedlog je odbijen", link: ver(p.verzija) };
    case "poziv": return { tekst: `${who(p.od)} te poziva kao kolaboratora`, link: ver(p.verzija) };
    case "kolaborator_prihvatio": return { tekst: `Poziv je prihvaćen: ${who(p.ko)}`, link: ver(p.verzija) };
    case "glas": return { tekst: "Neko je glasao za tvoju verziju", link: p.za === "verzija" ? ver(p.id) : null };
    case "komentar": return { tekst: `Novi komentar: ${who(p.od)}`, link: ver(p.verzija) };
    default: return { tekst: "Novo obavještenje", link: null };
  }
}
