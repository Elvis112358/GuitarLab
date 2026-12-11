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
