// Posao programa iz editora (npr. „rijeci“ = Poravnaj s vokalom): pokreni pa čekaj, uz natpis koraka.
import * as api from "../api";
import { jobLabel } from "../library/view";
import type { Job } from "../types";

export async function runJob(id: string, kind: Job["kind"], onstep: (label: string) => void): Promise<void> {
  const job = await api.startJob(id, kind);
  onstep(jobLabel(job));
  for (;;) {
    await new Promise((r) => setTimeout(r, 1000));
    const j = (await api.jobs()).find((x) => x.id === job.id);
    if (!j || j.state === "gotovo") return;
    if (j.state === "greska" || j.state === "otkazano") throw new Error(j.error ?? jobLabel(j));
    const pct = j.progress > 0 ? ` ${Math.round(j.progress * 100)} %` : "";
    onstep(`${jobLabel(j)}${pct}`);
  }
}

/** Zalijepi tekst u nacrt bez stihova: .lrc odmah vrati nacrt s akordima iznad riječi; običan tekst čeka
 *  poravnanje (posao „rijeci“), pa tekst/akordi stavi akorde nacrta iznad riječi koja se pjeva. Bez tekst/pripremi:
 *  nacrt u editoru još nema stihova (tekst.txt je već napisan na disku). */
export async function pasteLyrics<T>(
  post: (route: string, body?: Record<string, unknown>) => Promise<unknown>,
  run: () => Promise<void>,
  text: string,
): Promise<T> {
  const r = (await post("tekst/zalijepi", { text })) as T | { tekst?: string };
  if (r && typeof r === "object" && (r as { tekst?: string }).tekst === "ceka_poravnanje") {
    await run();
    return (await post("tekst/akordi")) as T;
  }
  return r as T;
}
