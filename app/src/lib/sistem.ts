// Ekran sistema korisničke verzije: modeli za analizu i nova verzija programa (iz GET /api/info).
import type { Info, Job } from "./types";

export function megabytes(bytes: number): string {
  const fmt = (x: number) => (x >= 10 ? Math.round(x).toString() : x.toFixed(1).replace(".", ",").replace(/,0$/, ""));
  return bytes >= 1e9 ? `${fmt(bytes / 1e9)} GB` : `${fmt(bytes / 1e6)} MB`;
}

const running = (j: Job | null | undefined) => !!j && (j.state === "ceka" || j.state === "radi");

export type ModelsView =
  | { kind: "nista" }
  | { kind: "prvi"; size: string }
  | { kind: "preuzima"; progress: number }
  | { kind: "greska"; message: string; size: string }
  | { kind: "novi"; version: string; size: string }
  | { kind: "offline" };

export function modelsView(info: Info | null): ModelsView {
  const m = info?.modeli;
  if (!m) return { kind: "nista" };
  if (running(m.posao)) return { kind: "preuzima", progress: m.posao!.progress };
  const size = megabytes(m.za_preuzimanje);
  if (m.posao?.state === "greska" && !m.azurno) return { kind: "greska", message: m.posao.error ?? "nepoznata greška", size };
  if (!m.spremno) return m.dostupna ? { kind: "prvi", size } : { kind: "offline" };
  if (!m.azurno && m.dostupna && !m.treba_novi_program && m.za_preuzimanje > 0) return { kind: "novi", version: m.dostupna, size };
  return { kind: "nista" };
}

export type ProgramView =
  | { kind: "nista" }
  | { kind: "nova"; version: string; notes: string; size: string }
  | { kind: "preuzima"; version: string; progress: number }
  | { kind: "spremna"; version: string; notes: string }
  | { kind: "greska"; version: string; message: string; size: string };

export function programView(info: Info | null): ProgramView {
  const p = info?.program;
  if (!p) return { kind: "nista" };
  if (running(p.posao)) return { kind: "preuzima", version: p.verzija, progress: p.posao!.progress };
  if (p.preuzeto) return { kind: "spremna", version: p.verzija, notes: p.napomene };
  const size = megabytes(p.velicina);
  if (p.posao?.state === "greska") return { kind: "greska", version: p.verzija, message: p.posao.error ?? "nepoznata greška", size };
  return { kind: "nova", version: p.verzija, notes: p.napomene, size };
}

export function sistemPoll(info: Info | null): number {
  if (!info) return 5000;
  return running(info.modeli?.posao) || running(info.program?.posao) ? 1000 : 60000;
}
