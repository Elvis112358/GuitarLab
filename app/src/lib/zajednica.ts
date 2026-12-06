// „Iz zajednice“ (admin program): stavke iz GET /api/zajednica (desktop/zajednica.py) i filteri liste.

export type Stanje = "novo" | "izmijenjeno" | "uvezeno" | "odbaceno";

export interface StavkaZajednice {
  version_id: number;
  naziv: string;
  izvodjac: string;
  vlasnik: { ime: string; trusted: boolean };
  glasova: number;
  youtube: string | null;
  youtube_naslov: string | null;
  revizija: number;
  ispravki: number;
  stanje: Stanje | string;
  song_id_lokalno: string | null;
  audio: boolean;  // lokalna pjesma ima mp3/wav (uvezena ga čeka)
}

export interface FilterZajednice {
  trusted: boolean;
  minGlasova: number;
  samoMoje: boolean;  // pjesme koje već postoje lokalno (svoje ili uvezene)
  samoIspravke: boolean;
  stanja: string[];  // prazno = sva stanja
}

export function filterItems(items: StavkaZajednice[], f: FilterZajednice): StavkaZajednice[] {
  return items.filter((i) =>
    (!f.trusted || i.vlasnik.trusted) && i.glasova >= f.minGlasova && (!f.samoMoje || i.song_id_lokalno !== null)
    && (!f.samoIspravke || i.ispravki > 0) && (!f.stanja.length || f.stanja.includes(i.stanje)));
}

const LABELS: Record<string, string> = { novo: "Novo", izmijenjeno: "Izmijenjeno", uvezeno: "Uvezeno", odbaceno: "Odbačeno" };

export function stanjeLabel(stanje: string): string {
  return LABELS[stanje] ?? stanje;
}

// GET /api/songs/<id>/zajednica/prijedlozi (desktop/prijedlozi.py)
export interface PrijedlogTakta {
  dio: number;
  takt: number;
  naziv_dijela: string;
  od_s: number;
  stari: string[];
  novi: string[];
  taktova: number;  // automatska izmjena obuhvata i sljedeće taktove u kojima isti akord zvuči
  izmjene: { k: number; label: string }[] | null;
  rucno: boolean;
}

export interface PrijedloziZajednice {
  struktura_ista: boolean;
  prijedlozi: PrijedlogTakta[];
  tekst_servera: string | null;
  version_id: number;
  revizija: number;
  autor: string;
}
