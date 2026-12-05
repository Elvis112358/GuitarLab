// Oblici JSON-a sa servera (desktop/library.py, player.py, jobs.py, review.py).

export interface Job {
  id: string;
  song_id: string;
  kind: "razdvajanje" | "analiza" | "priprema";
  lane: "teski" | "laki";
  steps: string[];
  state: "ceka" | "radi" | "gotovo" | "greska" | "otkazano";
  command: string | null;
  step: string | null;
  progress: number;
  error: string | null;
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

export interface PlayerData {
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
  chords_source: "ground_truth" | "analiza" | null;
  akordi: SongState["akordi"];
}

export interface ReviewData {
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
  [k: string]: unknown;
}
