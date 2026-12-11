// Stanje editora akorada za jednu pjesmu. Server ne drži stanje: svaki POST nosi cijele podatke (`data`).
import { ApiError } from "../api";
import type { AnalizaInfo, IzborAnalize, Nivo, ReviewData } from "../types";
import { checkMessage, type CheckResult, type FillReport, type Message, type SectionReport } from "./messages";
import { deleteChord } from "./timeline";

export interface ReviewApi {
  get(id: string): Promise<ReviewData>;
  post<T>(id: string, route: string, body: Record<string, unknown>): Promise<T>;
}

export type Summary = Record<string, number> | null | undefined;
export interface Status { text: string; kind: "ok" | "err" }
export interface TextDoc { text: string; report: SectionReport | null }

/** Poruka poslije Primijeni: koliko je akorada na traci zadržano, izbrisano, dodano i promijenjeno. */
export function applyMessage(sum: Summary): Status {
  if (!sum) return { kind: "err", text: "Tekst je sasvim drugačiji od trake, pa je sve poravnato iznova. Spremi nacrt." };
  const parts = [`zadržano ${sum.zadrzano}`];
  if (sum.izbrisano) parts.push(`izbrisano ${sum.izbrisano}`);
  if (sum.dodano) parts.push(`dodano ${sum.dodano}`);
  if (sum.promijenjeno) parts.push(`promijenjeno ${sum.promijenjeno}`);
  const q = sum.dodano || sum.promijenjeno ? " (novi i promijenjeni imaju „?“)" : "";
  return { kind: "ok", text: `akordi.txt sačuvan. Akordi: ${parts.join(", ")}${q}. Spremi nacrt.` };
}

/** Broj reda iz poruke greške servera („red 12: …“), ili null. */
export function errorLine(message: string): number | null {
  const m = /red (\d+)/.exec(message);
  return m ? +m[1] : null;
}

function izborIz(b: Record<string, unknown>): IzborAnalize | null {
  if (!Array.isArray(b.analize)) return null;
  return { analize: b.analize as AnalizaInfo[], aktivna: (b.aktivna ?? null) as Nivo | null, osnova: (b.osnova ?? null) as Nivo | null };
}

export class ReviewStore {
  readonly id: string;
  private api: ReviewApi;
  state: "ucitavam" | "priprema" | "spremno" | "greska" = $state("ucitavam");
  error = $state("");
  data: ReviewData | null = $state(null);
  dirty = $state(false);
  selected = $state(-1);
  status: Status | null = $state(null);
  vocal: number[] = $state([]);
  /** Pjesma nema akordi.txt: prvo se zalijepi tekst (faza 11). */
  needsText = $state(false);
  /** Sačuvane analize, aktivna i startna (admin); stiže i uz 409 „pripremi“, kad podataka još nema. */
  izbor: IzborAnalize | null = $state(null);

  constructor(id: string, api: ReviewApi) {
    this.id = id;
    this.api = api;
  }

  async load(): Promise<void> {
    this.state = "ucitavam";
    try {
      this.data = await this.api.get(this.id);
      this.izbor = izborIz(this.data as unknown as Record<string, unknown>);
      this.dirty = false;
      this.selected = -1;
      this.state = "spremno";
    } catch (e) {
      if (e instanceof ApiError && e.status === 409 && e.body.priprema) {
        this.izbor = izborIz(e.body);
        this.state = "priprema";
        this.needsText = !!e.body.tekst;
      }
      else {
        this.error = (e as Error).message;
        this.state = "greska";
      }
    }
  }

  /** POST na rutu pregleda; uvijek s trenutnim podacima. */
  post<T>(route: string, extra: Record<string, unknown> = {}): Promise<T> {
    return this.api.post<T>(this.id, route, { data: $state.snapshot(this.data), ...extra });
  }

  /** Odgovor servera s novim podacima postaje stanje; vraća sažetak promjene ako ga ima. */
  apply(res: ReviewData & { summary?: Summary }): Summary {
    const { summary, ...rest } = res;
    this.data = rest as ReviewData;
    this.dirty = true;
    return summary;
  }

  touch(): void {
    this.dirty = true;
  }

  async save(confirm: boolean): Promise<string> {
    const r = await this.post<{ path: string; reviewed: boolean }>("save", { confirm });
    if (this.data) this.data.reviewed = r.reviewed;
    this.dirty = false;
    return r.path;
  }

  /** Briše akord i; vrijeme preuzme prethodni (prvi daje sljedećem). Vraća indeks akorda koji je preuzeo vrijeme. */
  remove(i: number): number {
    if (!this.data) return -1;
    const before = this.data.chords.length;
    const k = deleteChord(this.data.chords, i);
    if (k < 0) return k;
    // Spojeni isti susjed nestaje zajedno s izbrisanim: server traži tačan broj akorada koji fale u odnosu na tekst.
    this.data.deleted = (this.data.deleted ?? 0) + before - this.data.chords.length;
    this.selected = k;
    this.dirty = true;
    return k;
  }

  /** Indeks akorda među akordima iz teksta (bez X), kako ga traži server. */
  realIndex(i: number): number {
    return (this.data?.chords ?? []).slice(0, i).filter((c) => c.c !== "X").length;
  }

  pending(): number {
    return (this.data?.chords ?? []).filter((c) => c.flag && !c.confirmed).length;
  }

  async loadVocal(): Promise<void> {
    try {
      this.vocal = (await this.post<{ suggest: number[] }>("sections/vocal")).suggest;
    } catch {
      this.vocal = [];
    }
  }

  /** Tekst za pogled Tekst: prijedlog iz trake kakav jeste, inače akordi.txt sa servera. */
  async openText(proposal?: { text: string; report: SectionReport }): Promise<TextDoc> {
    if (proposal) return { text: proposal.text, report: proposal.report };
    const r = await this.post<{ text: string }>("chart/text");
    return { text: r.text, report: null };
  }

  /** Provjera dok se kuca, bez upisa. */
  async check(text: string): Promise<Message> {
    return checkMessage(await this.post<CheckResult>("chart/check", { text }));
  }

  /** Cijeli tekst pjesme rasporedi u prazna mjesta „…“; ništa se ne upisuje. */
  fill(text: string, lyrics: string): Promise<{ text: string; report: FillReport }> {
    return this.post("chart/fill", { text, lyrics });
  }

  /** Primijeni: server upiše akordi.txt i spoji ga s trakom. */
  async applyText(text: string): Promise<Summary> {
    const summary = this.apply(await this.post<ReviewData & { summary?: Summary }>("chart", { text }));
    this.selected = -1;
    return summary;
  }

  say(text: string, kind: Status["kind"] = "ok"): void {
    this.status = { text, kind };
  }
}
