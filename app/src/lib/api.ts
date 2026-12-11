// Klijent lokalnog servera (desktop/server.py). Greška servera je uvijek {"error": "..."}.
import type { Info, Job, KodStanje, Nalog, Nivo, Objava, PlayerData, PotvrdjeneIzvjestaj, PotvrdjeneStanje, ReviewData, SongState } from "./types";
import type { PrijedloziZajednice, StavkaZajednice } from "./zajednica";

export class ApiError extends Error {
  constructor(public status: number, message: string, public body: Record<string, unknown> = {}) {
    super(message);
  }
}

export function songUrl(id: string, ...rest: string[]): string {
  return ["/api/songs", encodeURIComponent(id), ...rest].join("/");
}

async function call<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, init);
  const text = await r.text();
  let body: Record<string, unknown> = {};
  try {
    body = text ? JSON.parse(text) : {};
  } catch {
    body = {};
  }
  if (!r.ok) throw new ApiError(r.status, typeof body.error === "string" ? body.error : `Greška servera (${r.status})`, body);
  return body as T;
}

const post = <T>(url: string, body: unknown) =>
  call<T>(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

export const songs = async () => (await call<{ songs: SongState[] }>("/api/songs")).songs;
export const player = (id: string) => call<PlayerData>(songUrl(id, "player"));
export const closeWordsNotice = (id: string) => post<{ ok: boolean }>(songUrl(id, "rijeci", "poruka", "zatvori"), {});
export const jobs = async () => (await call<{ jobs: Job[] }>("/api/jobs")).jobs;
export const startJob = (id: string, vrsta: Job["kind"], nivo?: Nivo) =>
  post<Job>(songUrl(id, "jobs"), nivo ? { vrsta, nivo } : { vrsta });
export const nivoi = (songId?: string) =>
  call<{ trajanje_s: number | null; nivoi: { id: Nivo; procjena_s: number | null }[] }>(
    songId ? `/api/analiza/nivoi?song=${encodeURIComponent(songId)}` : "/api/analiza/nivoi");
export const setAktivna = (id: string, nivo: Nivo) => post<PlayerData>(songUrl(id, "aktivna"), { nivo });
export const setOsnova = (id: string, nivo: Nivo) =>
  post<{ posao: Job | null; aktivna: Nivo; osnova: Nivo }>(songUrl(id, "osnova"), { nivo });
export const cancelJob = (jobId: string) => post<Job>(`/api/jobs/${encodeURIComponent(jobId)}/cancel`, {});
export const review = (id: string) => call<ReviewData>(songUrl(id, "review"));
export const reviewPost = <T>(id: string, route: string, body: Record<string, unknown>) =>
  post<T>(`${songUrl(id, "review")}/${route}`, body);

export function upload(file: File, nivo?: Nivo): Promise<{ id: string; job: Job | null }> {
  const type = file.name.toLowerCase().endsWith(".wav") ? "audio/wav" : "audio/mpeg";
  const n = nivo ? `&nivo=${nivo}` : ""; // korisnička verzija ne šalje nivo
  return call(`/api/songs/upload?name=${encodeURIComponent(file.name)}${n}`, {
    method: "POST", headers: { "Content-Type": type }, body: file,
  });
}

export const kod = () => call<KodStanje>("/api/admin/kod");
export const povuciKod = () => post<KodStanje>("/api/admin/kod/povuci", {});
export const info = (refresh = false) => call<Info>(refresh ? "/api/info?osvjezi=1" : "/api/info");
export const downloadModels = () => post<Job>("/api/modeli/preuzmi", {});
export const downloadProgram = () => post<Job>("/api/program/preuzmi", {});
export const installProgram = () => post<{ ok: boolean }>("/api/program/instaliraj", {});

// nalog na serveru i objava verzije (bez audija)
export const nalog = () => call<Nalog>("/api/nalog");
export const odjava = () => post<Nalog>("/api/nalog/odjava", {});
export const objava = (id: string) => call<Objava>(songUrl(id, "objava"));
export const objavi = (id: string, body: { javno: boolean; tekst_javno: boolean }) => post<Objava>(songUrl(id, "objavi"), body);
export const youtube = (id: string) => call<{ youtube: string | null }>(songUrl(id, "youtube"));
export const setYoutube = (id: string, link: string) => post<{ youtube: string }>(songUrl(id, "youtube"), { youtube: link });
export const potvrdjene = () => call<PotvrdjeneStanje>("/api/potvrdjene");
export const objaviPotvrdjene = () => post<PotvrdjeneIzvjestaj>("/api/potvrdjene/objavi", {});
// Iz zajednice (samo admin): keš izvoza sa servera, uvoz u training/, prijedlozi po taktu za lokalnu pjesmu
export const zajednica = () => call<{ stavke: StavkaZajednice[]; prijavljen: boolean }>("/api/zajednica");
export const povuci = () => post<{ nove: number; ukupno: number }>("/api/zajednica/povuci", {});
export const uvezi = (vid: number) => post<{ song_id: string; folder: string }>(`/api/zajednica/${vid}/uvezi`, {});
export const odbaci = (vid: number) => post<{ ok: boolean }>(`/api/zajednica/${vid}/odbaci`, {});
export const prijedloziZajednice = (id: string) => call<PrijedloziZajednice>(songUrl(id, "zajednica/prijedlozi"));
export const osnovaZajednice = (id: string) => post<{ ok: boolean; revizija: number }>(songUrl(id, "zajednica/osnova"), {});
