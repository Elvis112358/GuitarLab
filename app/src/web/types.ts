// Oblici odgovora servera (server/routes/*.py).

export interface Korisnik {
  id: number;
  ime: string;
  email?: string;
  trusted?: boolean;
  admin?: boolean;
  salje_ispravke?: boolean;
}

export interface Osoba {
  id: number;
  ime: string;
}

export interface Takt {
  akordi: string[];
  tekst: string;
}

export interface Dio {
  naziv: string;
  instrumental: boolean;
  taktovi: Takt[];
}

export interface VersionDoc {
  format: number;
  tonalitet: string | null;
  dijelovi: Dio[];
}

export type Uloga = "vlasnik" | "kolaborator" | "pozvan" | null;

export interface Verzija {
  id: number;
  song: { id: number; naziv: string; izvodjac: string };
  vlasnik: Osoba | null;
  javno: boolean;
  tekst_javno: boolean;
  tonalitet: string | null;
  bpm: number | null;
  youtube: string | null;
  youtube_id?: string | null;
  youtube_naslov?: string | null;
  revizija: number;
  glasova: number;
  moj_glas: boolean;
  uloga: Uloga;
  azurirano: string;
  doc?: VersionDoc;
}

export interface Kartica {
  id: number;
  naziv: string;
  izvodjac: string;
  verzija: number;
  glasova: number;
  verzija_id: number;
}

export interface Prijedlog {
  id: number;
  verzija: number;
  autor: Osoba | null;
  dio: number;
  takt: number;
  stari: string[];
  novi: string[];
  obrazlozenje: string;
  status: "na_cekanju" | "usvojen" | "odbijen";
  razlog: string;
  vrijeme: string;
  pjesma?: { naziv: string; izvodjac: string };
}

export interface Obavjestenje {
  id: number;
  vrsta: string;
  podaci: Record<string, unknown>;
  procitano: boolean;
  vrijeme: string;
}
