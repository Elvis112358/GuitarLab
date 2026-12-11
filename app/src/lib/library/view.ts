// Biblioteka: grupisanje, pretraga, oznake poslova i tonaliteta.
import type { Job, SongState } from "../types";

export function fold(s: string): string {
  return s.toLowerCase().replace(/đ/g, "dj").normalize("NFD").replace(/[̀-ͯ]/g, "");
}

export interface Group { source: string; name: string; songs: SongState[] }

export function groupBySource(songs: SongState[], query: string, order: "naziv" | "izvodjac"): Group[] {
  const q = fold(query.trim());
  const groups: Group[] = [];
  for (const s of songs) {
    if (q && !fold(`${s.artist} ${s.title}`).includes(q)) continue;
    let g = groups.find((x) => x.source === s.source);
    if (!g) groups.push((g = { source: s.source, name: s.source_name, songs: [] }));
    g.songs.push(s);
  }
  const cmp = (a: string, b: string) => a.localeCompare(b, "bs", { sensitivity: "base" });
  for (const g of groups) {
    g.songs.sort((a, b) => order === "izvodjac" ? cmp(a.artist, b.artist) || cmp(a.title, b.title) : cmp(a.title, b.title));
  }
  return groups;
}

const COMMAND: Record<string, string> = { razdvajanje: "Razdvajanje traka", akordi: "Akordi i tempo", stereo: "Stereo gitare", gitara: "Note gitare", priprema: "Priprema pregleda", trake: "Trake za tekst", rijeci: "Vremena riječi", karaoke: "Glavni i prateći vokal", klavir_sw: "Klavir (SW)" };
const STEP: Record<string, string> = {
  demucs6s: "Demucs", becruily_guitar: "gitara (becruily)", becruily_demucs6s: "ostatak (Demucs)", spremanje: "spremanje", whisper: "učitavam Whisper", rijeci: "riječi",
  karaoke: "glavni vokal (karaoke)", klavir_sw: "klavir (SW)",
};

export function jobLabel(j: Job): string {
  if (j.state === "ceka") return "Čeka na red";
  if (j.state === "greska") return `Greška: ${j.error ?? "nepoznata"}`;
  if (j.state === "otkazano") return "Otkazano";
  if (j.state === "gotovo") return "Gotovo";
  const cmd = COMMAND[j.command ?? ""] ?? j.command ?? "";
  return j.step && j.step !== j.command && STEP[j.step] ? `${cmd}: ${STEP[j.step]}` : cmd;
}

export function stepStates(j: Job): { label: string; state: "gotovo" | "radi" | "ceka" }[] {
  const cur = j.command ? j.steps.indexOf(j.command) : -1;
  return j.steps.map((name, i) => ({
    label: COMMAND[name] ?? name,
    state: j.state === "gotovo" ? "gotovo" : j.state === "radi" && i < cur ? "gotovo"
      : j.state === "radi" && i === cur ? "radi" : "ceka",
  }));
}

export const activeJob = (s: SongState) => !!s.posao && (s.posao.state === "ceka" || s.posao.state === "radi");
export const pollDelay = (songs: SongState[]) => (songs.some(activeJob) ? 1000 : 10000);

// Tonalitet kako se kaže kod nas: H umjesto B, B umjesto A#, mol malim slovima (h-mol, fis-mol).
const DUR = ["C", "Cis", "D", "Dis", "E", "F", "Fis", "G", "Gis", "A", "B", "H"];
const PC: Record<string, number> = { C: 0, "C#": 1, Db: 1, D: 2, "D#": 3, Eb: 3, E: 4, F: 5, "F#": 6, Gb: 6, G: 7, "G#": 8,
  Ab: 8, A: 9, "A#": 10, Bb: 10, B: 11, H: 11 };

export function keyName(key: string | null): string {
  const m = key ? /^([A-H][#b]?)(m?)$/.exec(key) : null;
  if (!m || PC[m[1]] === undefined) return key ?? "–";
  const name = DUR[PC[m[1]]];
  return m[2] ? `${name.toLowerCase()}-mol` : `${name}-dur`;
}
