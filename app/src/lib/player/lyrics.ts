// Veza akorda na traci i akorda u tekstu: tokeni redom, a isti uzastopni tokeni su jedan akord (kao _merge u engine/chart.py).
import type { Izvor, PlayerData, Word } from "../types";

/** Ono što tekst uz pjesmu treba: dijele ga player (PlayerData) i editor (ReviewData). */
export type LyricsData = Pick<PlayerData, "chords" | "lines" | "words">;

export interface TokenRef {
  line: [sec: number, line: number];
  k: number;
}

/** Ključ je indeks u `data.chords`; vrijednost su svi tokeni tog akorda u tekstu (spojeni akord ih ima više). */
export function tokenMap(data: LyricsData): Map<number, TokenRef[]> {
  const groups: { sec: number; refs: TokenRef[] }[] = [];
  let prev: string | null = null;
  (data.lines ?? []).forEach((sec, si) => sec.lines.forEach((l, li) => l.chords.forEach(([, label], k) => {
    const ref: TokenRef = { line: [si, li], k };
    if (groups.length && label === prev) groups[groups.length - 1].refs.push(ref);
    else groups.push({ sec: si, refs: [ref] });
    prev = label;
  })));
  const out = new Map<number, TokenRef[]>();
  const real = data.chords.flatMap((c, i) => (c.c === "X" ? [] : [i]));
  if (real.length === groups.length) { // kao _attach_sections: akordi bez X idu redom kao u tekstu
    real.forEach((ci, j) => out.set(ci, groups[j].refs));
    return out;
  }
  // traka i tekst se još razlikuju (npr. izbrisan akord prije „Primijeni“): po dijelu, redom koliko ima
  const bySec = new Map<number, TokenRef[][]>();
  for (const g of groups) bySec.set(g.sec, [...(bySec.get(g.sec) ?? []), g.refs]);
  const used = new Map<number, number>();
  data.chords.forEach((c, i) => {
    if (c.c === "X" || c.sec < 0) return;
    const n = used.get(c.sec) ?? 0;
    const refs = bySec.get(c.sec)?.[n];
    if (!refs) return;
    used.set(c.sec, n + 1);
    out.set(i, refs);
  });
  return out;
}

// --- Tekst uz pjesmu (spec 2026-12-09, tačke 1–2): vremena stihova i riječi za prozor teksta ---

export interface TimedWord { text: string; s: number; e: number; low: boolean; est: boolean; izvor?: Izvor }
// cont: nastavak spojenog akorda (isti akord kao prethodni token): nosi isti akord, ali nije njegov početak
export interface TimedChord { label: string; chord: number | null; word: number | null; flag: boolean; cont: boolean }
export interface TimedLine {
  sec: number; li: number; name: string; first: boolean; // first: prvi red dijela (natpis dijela iznad)
  bars: boolean; // instrumentalni red (lyric null ili prazan): akordi kao taktovi
  words: TimedWord[]; chords: TimedChord[];
  s: number; e: number; whole: boolean; // whole: nema nijednog sidra, stih se ističe kao cjelina
}

export const LOW_P = 0.3; // riječ s manjom sigurnošću poravnanja je „low“ (vidi se samo u editoru)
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
export function timedLines(data: LyricsData): TimedLine[] {
  const byLine = new Map<string, [number, boolean][]>(); // "si,li" -> k -> [indeks u data.chords, nastavak]
  for (const [ci, refs] of tokenMap(data)) refs.forEach((ref, n) => {
    const key = ref.line.join(",");
    const arr = byLine.get(key) ?? [];
    arr[ref.k] = [ci, n > 0];
    byLine.set(key, arr);
  });
  const drafts: Draft[] = [];
  (data.lines ?? []).forEach((sec, si) => sec.lines.forEach((ln, li) => {
    const lyric = ln.lyric ?? "";
    const bars = !lyric.trim();
    const spans = [...lyric.matchAll(/\S+/g)].map((m) => [m.index, m.index + m[0].length] as [number, number]);
    const idx = byLine.get(`${si},${li}`) ?? [];
    const chords: TimedChord[] = ln.chords.map(([col, label], k) => {
      const [chord, cont] = idx[k] ?? [null, false];
      return { label, chord, cont, word: bars ? null : wordAt(spans, col), flag: chord !== null && !!data.chords[chord]?.flag };
    });
    // prava vremena imaju prednost; ono koje ide unazad se odbaci, pa je ta riječ procjena
    let last = -Infinity;
    const real = bars ? [] : spans.map((_, wi) => {
      const w = realTime(data.words?.[si]?.[li]?.[wi]);
      return w && w.s >= last ? ((last = w.s), w) : null;
    });
    const mapped = chords.filter((c) => c.chord !== null).map((c) => data.chords[c.chord!]);
    const starts = chords.filter((c) => c.chord !== null && !c.cont).map((c) => data.chords[c.chord!]);
    const anchors: [number, number][] = [];
    if (bars) {
      if (starts.length) anchors.push([0, starts[0].s]);
    } else {
      // sidro akorda samo za riječ bez pravog vremena, i samo između susjednih pravih vremena
      const nextReal: number[] = Array(real.length + 1).fill(Infinity);
      for (let wi = real.length - 1; wi >= 0; wi--) nextReal[wi] = real[wi + 1]?.s ?? nextReal[wi + 1];
      real.forEach((w, wi) => {
        if (w) { anchors.push([wi, w.s]); return; }
        const c = chords.find((x) => x.word === wi && x.chord !== null && !x.cont);
        if (!c) return;
        const t = data.chords[c.chord!].s;
        if ((!anchors.length || t >= anchors[anchors.length - 1][1]) && t <= nextReal[wi]) anchors.push([wi, t]);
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
  // stihovi bez sidra odmah iza reda dijele vrijeme do sljedećeg sidra s njegovim zadnjim riječima, po broju riječi
  // (akord stiha obično traje do sljedećeg akorda, pa bi inače prekrio stih bez akorda)
  const weight = (d: Draft) => Math.max(1, d.line.words.length);
  const wholeAfter: number[] = Array(drafts.length).fill(0);
  for (let i = drafts.length - 2; i >= 0; i--) {
    const n = drafts[i + 1];
    wholeAfter[i] = n.line.whole ? weight(n) + wholeAfter[i + 1] : 0;
  }

  let prevEnd = 0;
  drafts.forEach((d, r) => {
    const { line, real, anchors, chordEnd } = d;
    const next = nextStart[r];
    if (line.whole) {
      line.s = prevEnd;
      line.e = next === null ? line.s + 4 : line.s + Math.max(0, next - line.s) * weight(d) / (weight(d) + wholeAfter[r]);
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
          let room = ends.length ? Math.min(...ends) : ta + WORD_GAP * (n - ia);
          if (next !== null && wholeAfter[r]) room = Math.min(room, ta + (next - ta) * (n - ia) / (n - ia + wholeAfter[r]));
          end = Math.max(ta, room);
          line.e = end;
        }
        for (let k = ia; k < ib; k++) s[k] = ta + (end - ta) * (k - ia) / (ib - ia);
      }
      const end = line.e;
      line.words.forEach((w, k) => {
        const rt = real[k];
        if (rt) Object.assign(w, { s: rt.s, e: rt.e, est: false, low: (rt.p ?? 1) < LOW_P, izvor: rt.izvor ?? "whisper" });
        else Object.assign(w, { s: s[k], e: Math.max(s[k], k + 1 < n ? (real[k + 1]?.s ?? s[k + 1]) : end) });
      });
      line.s = line.words[0].s;
      line.e = line.words[n - 1].e;
    }
    prevEnd = line.e;
  });
  return drafts.map((d) => d.line);
}

/** Indeks akorda u `data.chords` koji svira u trenutku t, inače −1. */
export function playingChord(data: LyricsData, t: number): number {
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
