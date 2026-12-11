// Biblioteka: grupisanje, pretraga, oznake poslova i tonaliteta.
import type { Faza, Job, SongState } from "../types";
import { oko } from "./nivoi";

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
  udarci: "udarci i takt", akordi: "akordi", melodija: "melodija vokala", bas: "bas", gitare: "note na vratu", tonalitet: "tonalitet",
};

// Faze analize: naziv na kartici i rečenica za tooltip (spec „Rečenice faza“).
export const FAZE: Record<string, { naziv: string; opis: string }> = {
  razdvajanje: { naziv: "Razdvajanje traka", opis: "Model sluša cijelu pjesmu i dijeli je na šest traka: vokal, gitaru, bas, bubnjeve, klavir i ostalo." },
  vokali: { naziv: "Glavni i prateći vokal", opis: "Odvajam glavni glas od pratećih, za karaoke i sloj Vokal na vratu." },
  klavir: { naziv: "Klavir (SW)", opis: "Drugi model izdvaja klavir i klavijature čistije od Demucsa." },
  gitare: { naziv: "Note gitara", opis: "Na gitarskoj traci tražim svaku notu i dijelim gitare na lijevu i desnu, za slojeve Lead i Ritam." },
  akordi: { naziv: "Ritam, akordi i tonalitet", opis: "Iz traka tražim udarce i takt, prepoznajem akorde i tonalitet, pa pratim melodiju vokala i bas i raspoređujem note po vratu." },
  tekst: { naziv: "Tekst uz pjesmu", opis: "Slušam glavni vokal i tražim kad počinje svaka riječ teksta." },
};

// Posao „Dodaj tekst“ (spec 2026-12-11-dodaj-tekst): isti koraci kao priprema, ali korisniku znače ovo
const TEKST_FAZE: Record<string, string> = { rijeci: "Vremena riječi", priprema: "Akordi iznad riječi" };
const fazaNaziv = (id: string, kind?: string) =>
  (kind === "tekst" ? TEKST_FAZE[id] : undefined) ?? FAZE[id]?.naziv ?? COMMAND[id] ?? id;

export interface FazeView {
  faze: { id: string; naziv: string; stanje: Faza["stanje"]; fill: number; puls: boolean }[];
  tekuca: { naziv: string; pod: string; opis: string } | null;
  ostalo: string;
}

/** Trake po fazi i red ispod njih; now u epoch sekundama (kao pocetak i korak_pocetak sa servera). */
export function fazeView(j: Job, now: number): FazeView {
  const pod = j.step && j.step !== j.command && STEP[j.step] ? STEP[j.step] : "";
  if (!j.phases?.length) {  // stari server: faze su koraci
    const faze = stepStates(j).map((s, i) => ({ id: j.steps[i], naziv: s.label, stanje: s.state, fill: s.state === "gotovo" ? 1 : 0,
      puls: s.state === "radi" }));
    const cur = faze.find((f) => f.stanje === "radi");
    return { faze, tekuca: cur ? { naziv: cur.naziv, pod, opis: FAZE[cur.id]?.opis ?? "" } : null, ostalo: "" };
  }
  let preostalo: number | null = 0;
  const faze = j.phases.map((p) => {
    let fill = p.stanje === "gotovo" ? 1 : 0, puls = false;
    if (p.stanje === "radi") {
      if (p.procjena_s && j.korak_pocetak !== null) {
        const proteklo = (p.trajanje_s ?? 0) + Math.max(0, now - j.korak_pocetak); // trajanje_s: gotovi koraci iste faze
        fill = Math.min(0.95, proteklo / p.procjena_s);
        if (preostalo !== null) preostalo += Math.max(0, p.procjena_s - proteklo);
      } else {
        puls = true;
        preostalo = null;
      }
    } else if (p.stanje === "ceka") {
      preostalo = p.procjena_s === null || preostalo === null ? null : preostalo + p.procjena_s;
    }
    return { id: p.id, naziv: fazaNaziv(p.id, j.kind), stanje: p.stanje, fill, puls };
  });
  const cur = j.phases.find((p) => p.stanje === "radi");
  return {
    faze,
    tekuca: cur ? { naziv: fazaNaziv(cur.id, j.kind), pod, opis: FAZE[cur.id]?.opis ?? "" } : null,
    ostalo: preostalo === null ? "" : `još oko ${oko(preostalo)}`,
  };
}

/** „Analizirano za 12:40.“ iz zbira izmjerenih trajanja faza. */
export function gotovoRed(j: Job): string {
  const s = Math.round((j.phases ?? []).reduce((a, p) => a + (p.trajanje_s ?? 0), 0));
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = String(s % 60).padStart(2, "0");
  return `Analizirano za ${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${sec}.`;
}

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
