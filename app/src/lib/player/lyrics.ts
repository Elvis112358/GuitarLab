// Veza akorda na traci i akorda u tekstu: i-ti akord dijela dobija i-ti akord teksta tog dijela.
import type { ChartLine, PlayerData, Word } from "../types";

export interface TokenRef {
  line: [sec: number, line: number];
  k: number;
}

/** Ključ je indeks u `data.chords`. */
export function tokenMap(data: PlayerData): Map<number, TokenRef> {
  const out = new Map<number, TokenRef>();
  const tokens = (data.lines ?? []).map((sec, si) =>
    sec.lines.flatMap((l, li) => l.chords.map((_, k) => ({ line: [si, li] as [number, number], k }))));
  const used = new Map<number, number>();
  data.chords.forEach((c, i) => {
    if (c.c === "X" || c.sec < 0 || c.sec >= tokens.length) return;
    const n = used.get(c.sec) ?? 0;
    const tok = tokens[c.sec][n];
    if (!tok) return;
    used.set(c.sec, n + 1);
    out.set(i, tok);
  });
  return out;
}

export function activeToken(data: PlayerData, map: Map<number, TokenRef>, t: number): TokenRef | null {
  const i = data.chords.findIndex((c) => c.s <= t && t < c.e);
  return i < 0 ? null : map.get(i) ?? null;
}

export interface Segment {
  k: number | null; // redni broj akorda u stihu, null = tekst prije prvog akorda
  chord: string;
  text: string;
}

/** Stih podijeljen na komade: akord iznad teksta koji počinje u njegovoj koloni. */
export function segments(line: ChartLine): Segment[] {
  const out: Segment[] = [];
  const lyric = line.lyric ?? "";
  const first = line.chords[0]?.[0] ?? lyric.length;
  if (first > 0 && lyric.slice(0, first)) out.push({ k: null, chord: "", text: lyric.slice(0, first) });
  line.chords.forEach(([col, chord], k) => {
    const end = line.chords[k + 1]?.[0] ?? lyric.length;
    out.push({ k, chord, text: lyric.slice(col, Math.max(col, end)) });
  });
  return out;
}

// --- Tekst uz pjesmu (spec 2026-12-09, tačke 1–2): vremena stihova i riječi za prozor teksta ---

export interface TimedWord { text: string; s: number; e: number; low: boolean; est: boolean }
export interface TimedChord { label: string; chord: number | null; word: number | null; flag: boolean }
export interface TimedLine {
  sec: number; li: number; name: string; first: boolean; // first: prvi red dijela (natpis dijela iznad)
  bars: boolean; // instrumentalni red (lyric null ili prazan): akordi kao taktovi
  words: TimedWord[]; chords: TimedChord[];
  s: number; e: number; whole: boolean; // whole: nema nijednog sidra, stih se ističe kao cjelina
}

const LOW_P = 0.3; // riječ s manjom sigurnošću poravnanja je „low“ (vidi se samo u editoru)
const WORD_GAP = 0.4; // s po riječi prije prvog sidra stiha

/** Riječ ispod kolone akorda: riječ koja sadrži kolonu, u razmaku sljedeća, iza kraja zadnja. */
function wordAt(spans: [number, number][], col: number): number | null {
  if (!spans.length) return null;
  const i = spans.findIndex(([, end]) => end > col);
  return i < 0 ? spans.length - 1 : i;
}

function realTime(w: unknown): Word | null {
  const x = w as Word | null | undefined;
  return x && Number.isFinite(x.s) && Number.isFinite(x.e) ? x : null;
}

interface Draft { line: TimedLine; real: (Word | null)[]; anchors: [number, number][]; chordEnd: number | null }

/** Ravna lista svih redova teksta s vremenima; riječi bez vremena (ili bez rijeci.json) se procjenjuju iz akorada. */
export function timedLines(data: PlayerData): TimedLine[] {
  const byLine = new Map<string, number[]>(); // "si,li" -> k -> indeks u data.chords
  for (const [ci, ref] of tokenMap(data)) {
    const key = ref.line.join(",");
    const arr = byLine.get(key) ?? [];
    arr[ref.k] = ci;
    byLine.set(key, arr);
  }
  const drafts: Draft[] = [];
  (data.lines ?? []).forEach((sec, si) => sec.lines.forEach((ln, li) => {
    const lyric = ln.lyric ?? "";
    const bars = !lyric.trim();
    const spans = [...lyric.matchAll(/\S+/g)].map((m) => [m.index, m.index + m[0].length] as [number, number]);
    const idx = byLine.get(`${si},${li}`) ?? [];
    const chords: TimedChord[] = ln.chords.map(([col, label], k) => {
      const chord = idx[k] ?? null;
      return { label, chord, word: bars ? null : wordAt(spans, col), flag: chord !== null && !!data.chords[chord]?.flag };
    });
    const real = bars ? [] : spans.map((_, wi) => realTime(data.words?.[si]?.[li]?.[wi]));
    const mapped = chords.filter((c) => c.chord !== null).map((c) => data.chords[c.chord!]);
    const anchors: [number, number][] = [];
    if (bars) {
      if (mapped.length) anchors.push([0, mapped[0].s]);
    } else {
      real.forEach((w, wi) => {
        const c = chords.find((x) => x.word === wi && x.chord !== null);
        const t = w ? w.s : c ? data.chords[c.chord!].s : null;
        if (t !== null && (!anchors.length || t >= anchors[anchors.length - 1][1])) anchors.push([wi, t]);
      });
    }
    const line: TimedLine = { sec: si, li, name: sec.name, first: li === 0, bars, chords,
      words: spans.map(([a, b]) => ({ text: lyric.slice(a, b), s: 0, e: 0, low: false, est: true })),
      s: 0, e: 0, whole: !anchors.length };
    drafts.push({ line, real, anchors, chordEnd: mapped.length ? mapped[mapped.length - 1].e : null });
  }));

  // početak sljedećeg reda koji ima sidro (za kraj zadnjih riječi i za whole redove)
  const nextStart: (number | null)[] = Array(drafts.length).fill(null);
  for (let i = drafts.length - 2; i >= 0; i--) {
    const n = drafts[i + 1];
    nextStart[i] = n.anchors.length ? n.anchors[0][1] : nextStart[i + 1];
  }

  let prevEnd = 0;
  drafts.forEach(({ line, real, anchors, chordEnd }, r) => {
    const next = nextStart[r];
    if (line.whole) {
      line.s = prevEnd;
      line.e = Math.max(line.s, next ?? line.s + 4);
      for (const w of line.words) { w.s = line.s; w.e = line.e; }
    } else if (line.bars) {
      line.s = anchors[0][1];
      line.e = chordEnd ?? line.s;
    } else {
      const n = line.words.length;
      const s: number[] = Array(n).fill(0);
      const [i0, t0] = anchors[0];
      const lo = Math.min(t0, Math.max(prevEnd, t0 - WORD_GAP * i0));
      for (let k = 0; k < i0; k++) s[k] = lo + (t0 - lo) * k / i0;
      for (let a = 0; a < anchors.length; a++) {
        const [ia, ta] = anchors[a];
        const [ib, tb] = anchors[a + 1] ?? [n, NaN];
        let end = tb;
        if (a === anchors.length - 1) {
          const ends = [next, chordEnd].filter((x): x is number => x !== null);
          end = Math.max(ta, ends.length ? Math.min(...ends) : ta + WORD_GAP * (n - ia));
          line.e = end;
        }
        for (let k = ia; k < ib; k++) s[k] = ta + (end - ta) * (k - ia) / (ib - ia);
      }
      const end = line.e;
      line.words.forEach((w, k) => {
        const rt = real[k];
        if (rt) Object.assign(w, { s: rt.s, e: rt.e, est: false, low: (rt.p ?? 1) < LOW_P });
        else Object.assign(w, { s: s[k], e: k + 1 < n ? (real[k + 1]?.s ?? s[k + 1]) : end });
      });
      line.s = line.words[0].s;
      line.e = line.words[n - 1].e;
    }
    prevEnd = line.e;
  });
  return drafts.map((d) => d.line);
}

/** Indeks akorda u `data.chords` koji svira u trenutku t, inače −1. */
export function playingChord(data: PlayerData, t: number): number {
  return data.chords.findIndex((c) => c.s <= t && t < c.e);
}

// --- Prozor teksta: trenutni stih i riječ, broj redova, skok ---

export const LEAD = 0.4; // s: sljedeći stih postaje trenutni ovoliko prije početka
export type WindowMode = "vrat" | "bez_vrata" | "fokus";

const WINDOW: Record<WindowMode, { before: number; after: number }> = {
  vrat: { before: 2, after: 4 }, bez_vrata: { before: 3, after: 7 }, fokus: { before: 1, after: 4 } };

export function windowSize(mode: WindowMode): { before: number; after: number } {
  return { ...WINDOW[mode] };
}

/** Zadnji red koji je počeo (LEAD ranije); u pauzi između stihova ostaje prethodni; −1 prije prvog. */
export function currentLine(lines: TimedLine[], t: number): number {
  let cur = -1;
  lines.forEach((l, i) => { if (l.s - LEAD <= t) cur = i; });
  return cur;
}

/** Zadnja riječ koja je počela; −1 prije prve riječi i za stih koji se ističe kao cjelina. */
export function currentWord(line: TimedLine, t: number): number {
  if (line.whole) return -1;
  let cur = -1;
  line.words.forEach((w, i) => { if (w.s <= t) cur = i; });
  return cur;
}

export function seekTarget(line: TimedLine): number {
  return Math.max(0, line.s - 1);
}

/** „Strofa 1, stih 2 od 4“ za natpis iznad prozora. */
export function lineLabel(lines: TimedLine[], i: number): string {
  const l = lines[i];
  if (!l) return "";
  const n = lines.filter((x) => x.sec === l.sec).length;
  return `${l.name}, stih ${l.li + 1} od ${n}`;
}

/** scrollTop koji drži trenutni red na mjestu `before` (tops: offsetTop svakog reda). */
export function followTop(tops: number[], cur: number, before: number): number {
  if (cur < 0 || !tops.length) return 0;
  return tops[Math.max(0, Math.min(tops.length - 1, cur - before))];
}
