// Logika granica akorada na traci pregleda (prenesena iz starog pregleda akorada, isto ponašanje).
// Akordi su niz {c, s, e, sec, flag, confirmed} bez rupa: kraj jednog je početak sljedećeg.
import type { Chord } from "../types";

const MIN = 0.1; // s, najkraći akord kad kucanje gura susjede
const GAP = 0.05; // s, strelice ne smiju preći susjeda
const r = (v: number) => Math.round(v * 1000) / 1000;
const outside = (s: number, e: number): Chord => ({ c: "X", s, e, sec: -1, flag: false, confirmed: true });

/** Početak akorda i (= kraj akorda i-1), samo unutar susjeda (strelice). */
export function setBoundary(ch: Chord[], i: number, t: number): boolean {
  if (i <= 0 || i >= ch.length) return false;
  const prev = ch[i - 1], cur = ch[i];
  if (t <= prev.s + GAP || t >= cur.e - GAP) return false;
  prev.e = cur.s = r(t);
  return true;
}

/** Kao setBoundary, ali gura sljedeće (ili povlači prethodne) akorde na najmanje MIN; krajevi pjesme ostaju. */
export function pushBoundary(ch: Chord[], i: number, t: number): boolean {
  const n = ch.length;
  if (i <= 0 || i >= n) return false;
  t = r(t);
  if (t < ch[0].s + MIN * i - 1e-9 || t > ch[n - 1].e - MIN * (n - i) + 1e-9) return false;
  ch[i - 1].e = ch[i].s = t;
  for (let j = i; j < n - 1 && ch[j].e < ch[j].s + MIN - 1e-9; j++) ch[j].e = ch[j + 1].s = r(ch[j].s + MIN);
  for (let j = i - 1; j > 0 && ch[j].s > ch[j].e - MIN + 1e-9; j--) ch[j].s = ch[j - 1].e = r(ch[j].e - MIN);
  return true;
}

/** Svirani uvod koji tekst ne bilježi: prvi akord iz teksta počinje u t, a prije je „van teksta“ (X). */
export function setTextStart(ch: Chord[], t: number): boolean {
  t = r(t);
  const head = ch.length > 1 && ch[0].c === "X", first = ch[head ? 1 : 0], start = ch[0].s;
  if (t >= first.e - MIN) return false;
  if (t <= start + MIN) {
    if (head) ch.shift();
    ch[0].s = start;
  } else if (head) {
    ch[0].e = first.s = t;
  } else {
    ch.unshift(outside(start, t));
    first.s = t;
  }
  return true;
}

/** Isto za kraj: zadnji akord iz teksta završava u t, a poslije je X. */
export function setTextEnd(ch: Chord[], t: number): boolean {
  t = r(t);
  const n = ch.length, tail = n > 1 && ch[n - 1].c === "X", last = ch[tail ? n - 2 : n - 1], end = ch[n - 1].e;
  if (t <= last.s + MIN) return false;
  if (t >= end - MIN) {
    if (tail) ch.pop();
    ch[ch.length - 1].e = end;
  } else if (tail) {
    ch[n - 1].s = last.e = t;
  } else {
    ch.push(outside(t, end));
    last.e = t;
  }
  return true;
}

/** Kucanje kreće od sljedeće granice iza mjesta reprodukcije. */
export function tapStartIndex(ch: Chord[], now: number): number {
  const i = ch.findIndex((c) => now < c.e);
  return i < 0 ? ch.length : Math.max(1, i + 1);
}

/** Potvrdi sve akorde iz teksta (dijelovi van teksta se ne ocjenjuju); vraća koliko ih je. */
export function confirmAll(ch: Chord[]): number {
  let n = 0;
  for (const c of ch) if (c.c !== "X") { c.confirmed = true; n++; }
  return n;
}

/** Povlačenje ivice akorda i: „start“ je granica s prethodnim, „end“ sa sljedećim; push gura susjede. */
export function resizeEdge(ch: Chord[], i: number, edge: "start" | "end", t: number, push: boolean): boolean {
  const b = edge === "start" ? i : i + 1;
  return push ? pushBoundary(ch, b, t) : setBoundary(ch, b, t);
}

/** Koji akord potvrđuje „Potvrdi akord“: dok svira onaj koji se čuje, u pauzi izabrani; X nikad (-1). */
export function confirmTarget(ch: Chord[], playing: boolean, now: number, sel: number): number {
  const i = playing ? ch.findIndex((c) => now >= c.s && now < c.e) : sel;
  return i >= 0 && i < ch.length && ch[i].c !== "X" ? i : -1;
}

/** Briše akord i: vrijeme dobija prethodni (prvi: sljedeći); isti susjedi iz istog dijela se spoje. */
export function deleteChord(ch: Chord[], i: number): number {
  if (ch.length < 2 || i < 0 || i >= ch.length) return -1;
  const k = i > 0 ? i - 1 : 0;
  if (i > 0) ch[i - 1].e = ch[i].e; else ch[1].s = ch[0].s;
  ch.splice(i, 1);
  const a = ch[k], b = ch[k + 1];
  if (b && a.c === b.c && a.sec === b.sec) {
    a.e = b.e; a.confirmed = !!(a.confirmed && b.confirmed); a.flag = !!(a.flag || b.flag);
    ch.splice(k + 1, 1);
  }
  return k;
}

/** Granica dijela: akord iz teksta (bez X) čiji je početak najbliži t; vraća njegov redni broj. */
export function boundaryIndex(ch: Chord[], t: number): number {
  let best = -1, bestD = Infinity, k = -1;
  for (const c of ch) {
    if (c.c === "X") continue;
    k++;
    const d = Math.abs(c.s - t);
    if (d < bestD) { bestD = d; best = k; }
  }
  return best;
}

// Isto pravilo kao engine/chart.py is_instrumental: dio bez pjevanja po nazivu.
const INSTRUMENTAL = /^\s*(intro|uvod|instrumental|solo|outro|interlude|me(đ|dj)uigra|za(vr|vrš)etak)/i;
export function isInstrumental(name: string | null | undefined): boolean {
  return !!name && INSTRUMENTAL.test(name);
}
