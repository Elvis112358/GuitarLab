<script lang="ts">
  // Kucaj uz pjesmu (plan 2B, spec 2026-12-09 tačka 5b, platno „Kucaj uz pjesmu“). Akordi: razmaknica = sljedeći
  // akord počinje sada, 1–7 = akord iz palete počinje sada, Backspace poništava; „Završi kucanje“ stavi svaki kucnuti
  // akord iznad riječi koja se tada pjeva. Početak stihova: razmaknica = stih počinje sada (rijeci.json, izvor kucanje).
  import type { ReviewStore, Summary } from "../../lib/review/store.svelte";
  import type { PlayerData, ReviewData } from "../../lib/types";
  import { currentLine, playingChord, timedLines } from "../../lib/player/lyrics";
  import { lineState } from "../../lib/review/uzpjesmu";
  import { count, firstChordOfLine, lineCleared, moveFor, nextLyricLine, palette, paletteBlocked, restore, snapTap, snapshot, tapChord, TAP_LATENCY,
    type Snap } from "../../lib/review/kucanje";
  import { tapStartIndex } from "../../lib/review/timeline";
  import Tip from "../Tip.svelte";
  import { untrack } from "svelte";

  let { store, time, playing, onseek, onplay, onpause, ondone }: { store: ReviewStore; time: number; playing: boolean;
    onseek: (t: number) => void; onplay: () => void; onpause: () => void; ondone: () => void } = $props();

  const data = $derived(store.data!);
  const lines = $derived(timedLines(data));
  const cur = $derived(currentLine(lines, time));
  const now = $derived(playingChord(data, time));
  const pal = $derived(palette(data.chords));

  let mode = $state<"akordi" | "stihovi">("akordi");
  let snap = $state(true);
  let half = $state(true);
  let busy = $state(false);
  // sljedeći akord koji se kuca (indeks u data.chords) i sljedeći stih: od mjesta reprodukcije kad kucanje počne
  let k = $state(untrack(() => tapStartIndex(store.data!.chords, time)));
  let target = $state<number | null>(untrack(() => {
    const ls = timedLines(store.data!);
    return nextLyricLine(ls, Math.max(0, currentLine(ls, time)));
  }));
  let tapped = $state<number[]>([]); // kucnuti akordi (indeksi u data.chords)
  let lineTaps = $state<number[]>([]); // kucnuti stihovi (indeksi u lines)
  type Hist = { k: number; snap: Snap; relabel?: string };
  let hist: Hist[] = [];

  const nextLabel = $derived(mode === "akordi" ? (k < data.chords.length ? shown(data.chords[k].c) : "kraj")
    : target !== null ? `„${lines[target].words.slice(0, 3).map((w) => w.text).join(" ")}…“` : "kraj");

  function shown(c: string) { return c === "X" ? "dio van teksta" : c; }
  const sec = (v: number) => `${v >= 0 ? "+" : "−"}${Math.abs(v).toFixed(2).replace(".", ",")} s`;

  function tapAt(raw: number, label?: string) {
    const ch = data.chords;
    if (k >= ch.length) { store.say("Kucanje je stiglo do kraja pjesme. Završi kucanje.", "err"); return; }
    const t = snapTap(data.beat_grid, raw, half, snap);
    const before = snapshot(ch);
    if (!tapChord(ch, k, t)) {
      store.say(k === 0 ? "Prvi akord počinje s pjesmom; kucaj od sljedećeg." : `Udarac u ${t.toFixed(2)} s nije primijenjen: ne stanu svi akordi do kraja pjesme.`, "err");
      return;
    }
    hist.push({ k, snap: before, relabel: label });
    if (!tapped.includes(k)) tapped.push(k);
    store.say(`${shown(ch[k].c)} kucnut${snap && Math.abs(t - raw) > 0.005 ? `, pomjeren ${sec(t - raw)} na najbližu ${half ? "dobu ili pola dobe" : "dobu"}` : ""}. Sljedeći: ${k + 1 < ch.length ? shown(ch[k + 1].c) : "kraj"}.`);
    k++;
    store.touch();
  }

  async function paletteTap(i: number) {
    const lab = pal[i], raw = time - TAP_LATENCY;
    if (busy) return;
    const why = paletteBlocked(data.chords, k, lab);
    if (why || !lab) { store.say(why ?? "", "err"); return; }
    const old = data.chords[k].c;
    if (lab !== old && !(await relabel(k, lab))) return;
    tapAt(raw, lab !== old ? old : undefined);
  }

  async function relabel(i: number, lab: string): Promise<boolean> {
    busy = true;
    try {
      const keep = snapshot(store.data!.chords);
      store.apply(await store.post<ReviewData & { summary?: Summary }>("chord", { k: store.realIndex(i), label: lab }));
      restore(store.data!.chords, keep); // vremena kucanja još nisu spremljena: server vraća ona s trake, ista
      return true;
    } catch (e) {
      store.say((e as Error).message, "err");
      return false;
    } finally {
      busy = false;
    }
  }

  async function undo() {
    if (mode === "stihovi") return undoLine();
    const h = hist.pop();
    if (!h || busy) { store.say("Nema udarca za poništiti.", "err"); return; }
    if (h.relabel && !(await relabel(h.k, h.relabel))) { hist.push(h); return; }
    restore(store.data!.chords, h.snap);
    k = h.k;
    tapped = tapped.filter((x) => x !== h.k || hist.some((y) => y.k === h.k));
    store.touch();
    store.say(`Poništeno. Sljedeći: ${shown(store.data!.chords[k].c)}.`);
  }

  async function tapLine(raw: number) {
    if (target === null) { store.say("Svi stihovi su kucnuti. Završi kucanje.", "err"); return; }
    const l = lines[target], t = snapTap(data.beat_grid, raw, half, snap);
    const cleared = await lineTime(l.sec, l.li, t);
    if (cleared === null) return;
    lineTaps.push(target);
    store.say(`Stih kucnut u ${t.toFixed(2).replace(".", ",")} s.${lineCleared(cleared)}`);
    target = nextLyricLine(lines, target + 1);
  }

  async function undoLine() {
    const last = lineTaps.at(-1);
    if (last === undefined) { store.say("Nema udarca za poništiti.", "err"); return; }
    const l = lines[last];
    if ((await lineTime(l.sec, l.li, null)) === null) return;
    lineTaps.pop();
    target = last;
    store.say("Poništeno: stih opet čeka.");
  }

  /** Vrati broj kasnijih stihova koji su izgubili vremena (počinjali su prije udarca), ili null kad nije uspjelo. */
  async function lineTime(s: number, li: number, t: number | null): Promise<number | null> {
    busy = true;
    try {
      const r = await store.post<Pick<PlayerData, "words" | "words_notice"> & { obrisano?: number }>("rijeci/stih", { sec: s, li, s: t });
      data.words = r.words;
      data.words_notice = r.words_notice;
      return r.obrisano ?? 0;
    } catch (e) {
      store.say((e as Error).message, "err");
      return null;
    } finally {
      busy = false;
    }
  }

  function fromLine(i: number) {
    const l = lines[i];
    if (mode === "akordi") {
      const c = firstChordOfLine(l);
      if (c === null) { store.say("U ovom redu ne počinje nijedan akord.", "err"); return; }
      k = c;
      onseek(Math.max(0, data.chords[c].s - 2));
    } else {
      if (l.bars) return;
      target = i;
      onseek(Math.max(0, (i > 0 ? lines[i - 1].e : l.s) - 1));
    }
    onplay();
  }

  /** Kraj: svaki kucnuti akord ide iznad riječi koja se pjeva u njegovom početku (samo u istom stihu). */
  async function finish() {
    onpause();
    let moved = 0;
    if (mode === "akordi" && data.words) {
      busy = true;
      try {
        for (const idx of [...tapped].sort((a, b) => a - b)) {
          const m = moveFor(timedLines(store.data!), idx, store.data!.chords[idx].s);
          if (!m) continue;
          const keep = snapshot(store.data!.chords);
          store.apply(await store.post<ReviewData & { summary?: Summary }>("uz/move", { sec: m.sec, li: m.line, ci: m.ci, word: m.word }));
          restore(store.data!.chords, keep);
          moved++;
        }
      } catch (e) {
        store.say(`Kucanje je na traci, ali premještanje akorda je stalo: ${(e as Error).message}`, "err");
        busy = false;
        ondone();
        return;
      }
      busy = false;
    }
    store.say(mode === "akordi"
      ? `Kucanje gotovo, kucnuto: ${count(tapped.length, "akord", "akorda", "akorada")}${moved ? `; iznad riječi koja se pjeva premješteno: ${count(moved, "akord", "akorda", "akorada")} (akordi.txt sačuvan)` : ""}. Spremi nacrt.`
      : `Kucanje gotovo, početak ima: ${count(lineTaps.length, "stih", "stiha", "stihova")}. Riječi u njima su procjena.`);
    ondone();
  }

  function onkey(e: KeyboardEvent) {
    const el = e.target as HTMLElement;
    if (el.closest("input, select, textarea") || document.querySelector("dialog[open]")) return;
    if (e.code === "Space") {
      e.preventDefault();
      if (e.repeat || busy) return;
      if (!playing) { onplay(); return; }
      const raw = time - TAP_LATENCY;
      if (mode === "akordi") tapAt(raw); else tapLine(raw);
    } else if (e.key === "Backspace") { e.preventDefault(); undo(); }
    else if (mode === "akordi" && /^Digit[1-7]$/.test(e.code)) { e.preventDefault(); if (!e.repeat) paletteTap(+e.code.slice(5) - 1); }
    else if (e.key === "Escape") finish();
  }
</script>

<svelte:window onkeydown={onkey} />

<div class="kucanje panel" aria-label="Kucaj uz pjesmu">
  <div class="top">
    <div class="seg" role="group" aria-label="Šta kucaš">
      <button type="button" aria-pressed={mode === "akordi"} onclick={() => (mode = "akordi")}>Akordi</button>
      <button type="button" aria-pressed={mode === "stihovi"} onclick={() => (mode = "stihovi")}>Početak stihova</button>
    </div>
    <label class="muted"><input type="checkbox" bind:checked={snap} /> Poravnaj na dobu</label>
    <label class="muted"><input type="checkbox" bind:checked={half} disabled={!snap} /> i pola dobe</label>
    <Tip label="Poravnaj na dobu" text="Udarac se privuče na najbližu dobu (ili pola dobe) iz mreže taktova, jer akordi skoro uvijek mijenjaju na dobi." />
    <span class="sp"></span>
    <button type="button" class="btn pri" disabled={busy} onclick={finish}>Završi kucanje</button>
  </div>
  <button type="button" class="big" disabled={busy}
    onclick={() => (playing ? (mode === "akordi" ? tapAt(time - TAP_LATENCY) : tapLine(time - TAP_LATENCY)) : onplay())}>
    {#if playing}Razmaknica: {nextLabel} počinje sada{:else}Razmaknica: sviraj{/if}
  </button>
  {#if mode === "akordi"}
    <div class="pal" aria-label="Paleta akorada">
      {#each pal as p, i}<button type="button" class="btn chip" disabled={busy} onclick={() => paletteTap(i)}><b>{i + 1}</b> {p}</button>{/each}
      <span class="muted">Broj: taj akord počinje sada. Backspace poništava. Klik na red: kucaj od njega. Esc: kraj.</span>
    </div>
  {:else}
    <p class="muted hint">Razmaknica na prvu riječ svakog stiha. Backspace poništava. Klik na stih: kucaj od njega. Riječi u stihu se procjenjuju.</p>
  {/if}
</div>

<section class="uz" aria-label="Pjesma za kucanje">
  {#each lines as l, i (i)}
    {@const st = lineState(l)}
    <button type="button" class="row" class:cur={i === cur} class:target={mode === "stihovi" && i === target}
      class:kuc={mode === "stihovi" && st === "kucnuto"} onclick={() => fromLine(i)}>
      {#if l.first}<span class="head">{l.name}</span>{/if}
      <span class="chords">
        {#each l.chords as c}
          {#if !c.cont}
            <span class="ch" class:on={c.chord !== null && c.chord === now} class:next={mode === "akordi" && c.chord === k}
              class:done={c.chord !== null && tapped.includes(c.chord)}>{c.label}{#if c.chord !== null && tapped.includes(c.chord)}<span class="icon" aria-hidden="true">check</span>{/if}</span>
          {/if}
        {/each}
      </span>
      {#if !l.bars}<span class="lyric">{l.words.map((w) => w.text).join(" ")}</span>{/if}
    </button>
  {/each}
</section>

<style>
  .kucanje { display: flex; flex-direction: column; gap: 10px; padding: 14px 16px; margin-bottom: 12px; }
  .top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; }
  .sp { flex: 1; }
  .seg { display: inline-flex; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
  .seg button { min-height: 40px; padding: 0 16px; border: none; background: transparent; color: var(--text); cursor: pointer; }
  .seg button[aria-pressed="true"] { background: var(--text); color: var(--bg); font-weight: 600; }
  .big { min-height: 56px; font-size: 18px; border-radius: 10px; border: 1px solid var(--accent); background: transparent; color: var(--text); cursor: pointer; }
  .big:disabled { opacity: 0.6; }
  .pal { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .chip { min-height: 36px; }
  .hint { margin: 0; }
  .uz { display: flex; flex-direction: column; gap: 4px; }
  .row { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; text-align: left; padding: 6px 10px; border: 1px solid transparent; border-radius: 8px; background: none; color: var(--text); cursor: pointer; font: inherit; }
  .row:hover { border-color: var(--line); }
  .row.cur { background: var(--panel); }
  .row.target { border-color: var(--accent); }
  .row.kuc .lyric { color: var(--accent); }
  .head { font-size: 12px; letter-spacing: 0.12em; text-transform: uppercase; color: var(--muted); }
  .chords { display: flex; flex-wrap: wrap; gap: 6px; }
  .ch { font-family: var(--f-head); font-size: 18px; padding: 0 6px; border: 1px solid transparent; border-radius: 6px; display: inline-flex; align-items: center; gap: 2px; }
  .ch.on { background: var(--text); color: var(--bg); }
  .ch.next { border-color: var(--accent); }
  .ch .icon { font-size: 16px; color: var(--accent); }
  .lyric { font-size: 17px; }
</style>
