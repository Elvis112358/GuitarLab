// Oblici JSON-a sa servera (desktop/library.py, player.py, jobs.py, review.py).

// Nivo analize (admin, spec 2026-12-11-nivoi-analize).
export type Nivo = "brza" | "srednja" | "duboka" | "korisnicka";

// Sačuvana analiza (admin, spec 2026-12-11-aktivna-analiza): startna je osnova za akorde u editoru.
export interface AnalizaInfo { nivo: Nivo; datum: string; model: string; dodaci: string[]; startna: boolean }
export interface IzborAnalize { analize?: AnalizaInfo[]; aktivna?: Nivo | null; osnova?: Nivo | null }

// Faza posla: uzastopni koraci iste faze (npr. stereo + gitara = note gitara), s procjenom i izmjerenim trajanjem.
export interface Faza {
  id: string;
  koraci: string[];
  procjena_s: number | null;
  trajanje_s: number | null;
  stanje: "ceka" | "radi" | "gotovo" | "greska";
}

export interface Job {
  id: string;
  song_id: string;
  kind: "razdvajanje" | "analiza" | "priprema" | "vokali" | "klavir" | "rijeci" | "gitare" | "becruily" | "tekst" | "modeli" | "program";
  lane: "teski" | "laki";
  steps: string[];
  state: "ceka" | "radi" | "gotovo" | "greska" | "otkazano";
  command: string | null;
  step: string | null;
  progress: number;
  error: string | null;
  nivo: Nivo | null;
  phases: Faza[];
  pocetak: number; // epoch sekunde
  korak_pocetak: number | null;
}

// GET /api/info (desktop/sistem.py): admin ili korisnička verzija, modeli i nova verzija programa.
export interface ModelsInfo {
  spremno: boolean;
  verzija: string | null;
  dostupna: string | null;
  za_preuzimanje: number;
  azurno: boolean;
  treba_novi_program: boolean;
  posao: Job | null;
}

export interface ProgramInfo {
  verzija: string;
  napomene: string;
  velicina: number;
  preuzeto: boolean;
  posao: Job | null;
}

export interface Info {
  nacin: "admin" | "korisnik";
  verzija: string;
  modeli: ModelsInfo | null;
  program: ProgramInfo | null;
  izmjene: Izmjena[];
  kod?: KodStanje;  // samo admin
}

export interface KodStanje {
  grana: string | null;
  commit: string | null;
  iza: number;
  ispred: number;
  cisto: boolean;
  moze_povuci: boolean;
  poruka: string | null;
}

export interface Izmjena {
  verzija: string;
  datum: string;
  novo: string[];
}

export interface SongState {
  id: string;
  title: string;
  artist: string;
  source: string;
  source_name: string;
  akordi: "nema" | "nacrt" | "potvrdjeno";
  trake: "nema" | "gotove";
  guitar_share: number | null;
  guitar_model: string | null;
  key: string | null;
  tempo: number | null;
  chords: string[];
  posao: Job | null;
  dodaci?: { vokali: boolean; klavir: boolean; gitare: boolean; becruily?: boolean }; // samo admin
}

export interface Chord {
  c: string;
  s: number;
  e: number;
  sec: number;
  flag: boolean;
  confirmed: boolean;
}

export interface ChartLine {
  chords: [number, string][]; // [kolona, oznaka u tonalitetu snimka]
  lyric: string | null; // null u instrumentalnim redovima
}

export interface ChartSection {
  name: string;
  lines: ChartLine[];
}

export interface Section {
  name: string;
  s: number;
  e: number;
  instrumental?: boolean;
}

export interface Stem {
  name: string;
  url: string;
}

// Nota melodije ili basa iz analize: p je stvarni ton (MIDI), gp ton kako se svira na gitari (za njega važe str i fret;
// žica 0 = niska E). Bolji model mijenja samo ove podatke, ne prikaz.
export interface Note {
  s: number;
  e: number;
  p: number;
  gp: number;
  str: number;
  fret: number;
  c?: number; // sigurnost 0–1 (faza 11 B); nema = sigurna
}

// Vokal (pyin na vokalu), Lead i Ritam gitara (basic-pitch na gitarskoj traci, podijeljeno), Bas; GP je admin referenca.
export type Layer = "akordi" | "vokal" | "lead" | "ritam" | "bas" | "gp";

export interface GpTrackData { naziv: string; uloga: string; notes: Note[] }

// Sloj gitare u jednom izvoru (note: podjela nota jedne trake; stereo: lijeva i desna traka).
export interface GuitarLayer { id: "lead" | "ritam"; naziv: string; uloga: "lead" | "ritam"; traka: string; notes: Note[] }
export interface Guitars { zadano: string; izvori: Record<string, { slojevi: GuitarLayer[] }> }

// Vrijeme riječi iz rijeci.json (desktop/rijeci.py): sekunde i sigurnost poravnanja 0–1.
// izvor: odakle je vrijeme riječi (plan 2B); bez polja je iz poravnanja s vokalom (Whisper)
export type Izvor = "whisper" | "kucanje" | "lrc" | "rucno";
export interface Word { s: number; e: number; p: number; izvor?: Izvor }

// Šta je popravka oštećenih vremena riječi vratila (tools/rijeci.py); stoji dok korisnik ne klikne „U redu“.
export interface WordsNotice { vrsta: "fajl" | "rijeci" | "nema"; verzija: string | null; vraceno: number; procjena: number }

export interface PlayerData extends IzborAnalize {
  id: string;
  title: string;
  artist: string;
  key: string | null;
  tempo: number | null;
  transpose: number;
  chords: Chord[];
  lines: ChartSection[] | null;
  sections: Section[];
  audio: string;
  stems: Stem[];
  guitar_model: string | null;
  vokali?: string | null; // "anvuew": pjesma ima glavni i prateći vokal (faza 11 C)
  klavir?: string | null; // "sw": klavir iz BS-RoFormer SW
  dodaci?: { vokali: boolean; klavir: boolean; gitare: boolean; becruily?: boolean; tekst?: boolean }; // admin: glavni/prateći vokal, SW klavir, note gitara, becruily gitara, Dodaj tekst
  chords_source: "ground_truth" | "prijedlog" | "analiza" | null; // prijedlog: tekst iz pripreme, još nije pregledan
  preuzeto?: { sta: string; iz: Nivo }[]; // admin: šta aktivna analiza uzima iz druge
  akordi: SongState["akordi"];
  notes: Note[];
  lead: Note[];
  ritam: Note[];
  bass: Note[];
  beats: number[];
  analiza: boolean; // postoji analysis.json (vokal, lead gitara, bas, udarci)
  nesigurno: { vokal: number; lead: number; ritam?: number }; // granice prigušivanja po sloju
  gitare?: Guitars | null; // izvori gitara (Lead i Ritam); nema u staroj analizi
  stara_gitara?: boolean; // analiza prije podjele gitara: lead ima obje gitare
  gp?: GpTrackData[]; // samo admin: GP poravnat sa snimkom
  words?: ((Word | null)[] | null)[][] | null; // paralelno s lines: po stihu vremena riječi (null = instrumental)
  words_notice?: WordsNotice | null;
}

export interface ReviewData extends IzborAnalize {
  song: string;
  source?: string;
  transpose: number;
  reviewed: boolean;
  chords: Chord[];
  sections: Section[];
  beat_grid: number[];
  align?: Record<string, unknown>;
  warnings: string[];
  lines: ChartSection[];
  deleted?: number;
  summary?: Record<string, number> | null;
  words?: PlayerData["words"]; // vremena riječi (rijeci.json), kao u playeru
  words_notice?: PlayerData["words_notice"];
  words_vokal?: "glavni" | "cijeli" | null; // koja vokalna traka je dala vremena riječi (faza 11 C: glavni vokal)
  [k: string]: unknown;
}

// Nalog programa na serveru (GET /api/nalog); refresh token nikad ne dolazi u preglednik.
export interface Nalog {
  server: string | null;
  prijavljen: boolean;
  ime?: string;
  email?: string;
  web: string | null;
}

export interface Objava {
  version_id: number | null;
  revizija?: number;
  url?: string | null;
  javno?: boolean;
  tekst_javno?: boolean;
  upozorenja?: string[];
}

// GET /api/potvrdjene i POST /api/potvrdjene/objavi (desktop/potvrdjene.py, samo admin)
export interface PotvrdjeneStanje {
  nove: number;
  za_azuriranje: number;
  bez_linka: number;
  prijavljen: boolean;
}

export interface PotvrdjeneIzvjestaj {
  objavljeno: string[];
  azurirano: string[];
  bez_izmjena: string[];
  bez_linka: string[];
  novija_na_serveru: string[];
  greske: { pjesma: string; poruka: string }[];
}
