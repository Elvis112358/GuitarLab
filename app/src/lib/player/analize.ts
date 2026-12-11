// Sačuvane analize (admin, spec 2026-12-11-aktivna-analiza): nazivi u padežima, opis u meniju, katanac i poruke.
import type { AnalizaInfo, Nivo } from "../types";

const NAZIV: Record<Nivo, [string, string, string]> = { // nominativ, lokativ, genitiv
  duboka: ["Duboka", "Dubokoj", "Duboke"],
  srednja: ["Srednja", "Srednjoj", "Srednje"],
  brza: ["Brza", "Brzoj", "Brze"],
  korisnicka: ["Korisnička", "Korisničkoj", "Korisničke"],
};
const DODATAK: Record<string, string> = { vokali: "glavni vokal", klavir: "SW klavir", gitare: "note gitara", becruily: "becruily" };
const UZET: Record<string, string> = { "note gitara": "uzete su", "glavni vokal": "uzet je", "stereo gitare": "uzete su" };

export const naziv = (n: Nivo) => NAZIV[n][0];
export const lokativ = (n: Nivo) => NAZIV[n][1];
export const genitiv = (n: Nivo) => NAZIV[n][2];

/** Drugi red opcije u meniju Analiza: startna „tvoji akordi“, ostale datum, model i dodaci. */
export function opisAnalize(a: AnalizaInfo, aktivna: Nivo | null): string {
  if (a.startna) return a.nivo === aktivna ? "tvoji akordi · zadana" : "tvoji akordi";
  const m = /^\d{4}-(\d{2})-(\d{2})/.exec(a.datum ?? "");
  const parts = [m ? `${Number(m[2])}.${Number(m[1])}.` : "", a.model ? `model ${a.model}` : ""].filter(Boolean);
  if (!parts.length) return "";
  return [...parts, ...(a.dodaci ?? []).map((d) => `+ ${DODATAK[d] ?? d}`)].join(" · ");
}

/** Akordi se uređuju samo na startnoj analizi (ili kad je nema). */
export const mozeUrediti = (aktivna: Nivo | null, osnova: Nivo | null) => osnova === null || aktivna === osnova;

/** „Brza nema note gitara ni glavni vokal: uzeti su iz Duboke.“ (po rečenica za svaku analizu iz koje je uzeto). */
export function porukaPreuzeto(aktivna: Nivo, preuzeto: { sta: string; iz: Nivo }[]): string | null {
  const po = new Map<Nivo, string[]>();
  for (const p of preuzeto ?? []) po.set(p.iz, [...(po.get(p.iz) ?? []), p.sta]);
  if (!po.size) return null;
  return [...po].map(([iz, sta]) => {
    const uzet = sta.length === 1 ? (UZET[sta[0]] ?? "uzeto je") : "uzeti su";
    return `${naziv(aktivna)} nema ${sta.join(" ni ")}: ${uzet} iz ${genitiv(iz)}.`;
  }).join(" ");
}

export const sljedeci = (i: number, d: number, n: number) => (i + d + n) % n;

export const upozorenje = (stara: Nivo, nova: Nivo) =>
  `Akordi iz ${genitiv(stara)} s tvojim ispravkama zamijenit će se akordima iz ${genitiv(nova)}. Stara verzija ostaje u istoriji (.arhiva i git).`;
