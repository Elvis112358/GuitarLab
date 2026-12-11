<script lang="ts">
  // Prozor teksta uz pjesmu (spec 2026-12-09, tačke 3–4; platno: red „Tekst uz pjesmu“): trenutni stih, riječ koja
  // se pjeva i akord koji svira su istaknuti. Sva vremena dolaze iz lib/player/lyrics.ts; ovdje je samo prikaz.
  import type { PlayerData, WordsNotice } from "../lib/types";
  import { noticeIcon, noticeText } from "../lib/player/poruka";
  import { currentLine, currentWord, followTop, lineLabel, playingChord, seekTarget, timedLines, windowSize,
    type TimedLine, type WindowMode } from "../lib/player/lyrics";
  import Tip from "./Tip.svelte";
  import { href } from "../lib/router";

  let { data, time, mode, onseek, notice = null, onnoticeclose, onfix }: { data: PlayerData; time: number; mode: WindowMode;
    onseek: (t: number) => void; notice?: WordsNotice | null; onnoticeclose?: () => void;
    onfix?: () => void } = $props(); // onfix: „Ispravi ovdje“ (samo admin program, ne u Fokusu)

  const lines = $derived(timedLines(data));
  const size = $derived(windowSize(mode));
  const cur = $derived(currentLine(lines, time));
  const playing = $derived(playingChord(data, time));
  const where = $derived(lineLabel(lines, cur));
  // u Fokusu nema dugmeta, pa praćenje uvijek radi
  let follow = $state(true);
  const following = $derived(follow || mode === "fokus");

  let box: HTMLDivElement;
  let height = $state(0);
  const rows: HTMLButtonElement[] = [];

  // redovi dobiju veličinu tek kad su vidljivi (Fokus je dijalog koji se otvara poslije), pa se mjeri ponovo
  let layout = $state(0);
  $effect(() => {
    const ro = new ResizeObserver(() => layout++);
    ro.observe(box);
    if (rows[0]) ro.observe(rows[0]);
    return () => ro.disconnect();
  });

  // visina prozora: before + 1 + after redova (medijan visine reda, jer naziv dijela red čini višim)
  $effect(() => {
    void mode; void lines; void layout;
    const hs = rows.filter(Boolean).map((r) => r.offsetHeight).sort((a, b) => a - b);
    const h = hs.length ? hs[Math.floor(hs.length / 2)] : 0;
    if (h) height = h * (size.before + 1 + size.after) + 2 * (size.before + size.after);
  });

  $effect(() => {
    void layout;
    if (!following || !box) return;
    const top = followTop(rows.map((r) => r?.offsetTop ?? 0), cur, size.before);
    if (Math.abs(box.scrollTop - top) < 1) return;
    const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
    box.scrollTo({ top, behavior: reduce ? "auto" : "smooth" });
  });

  const SCROLL_KEYS = new Set(["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End"]);
  function manual() { if (mode !== "fokus") follow = false; }
  // točkić, dodir ili tipke za skrol gase praćenje; programski skrol ga ne gasi
  $effect(() => {
    const onkey = (e: KeyboardEvent) => { if (SCROLL_KEYS.has(e.key)) manual(); };
    box.addEventListener("wheel", manual, { passive: true });
    box.addEventListener("touchstart", manual, { passive: true });
    // pritisak na samu traku za skrol (ne na stih) je povlačenje trake
    const ondown = (e: PointerEvent) => { if (e.target === box) manual(); };
    box.addEventListener("keydown", onkey);
    box.addEventListener("pointerdown", ondown);
    return () => { box.removeEventListener("wheel", manual); box.removeEventListener("touchstart", manual); box.removeEventListener("keydown", onkey);
      box.removeEventListener("pointerdown", ondown); };
  });
  function jump(l: TimedLine) { follow = true; onseek(seekTarget(l)); }

  function wordState(l: TimedLine, i: number, k: number): "now" | "sung" | "" {
    if (i < cur) return "sung";
    if (i > cur) return "";
    if (l.whole) return "sung"; // stih bez vremena riječi se ističe cijeli
    const w = currentWord(l, time);
    if (k === w && time < l.words[k].e) return "now";
    return k <= w ? "sung" : "";
  }
  const opacity = (i: number) => (i < cur ? 0.45 : i - cur <= 1 ? 1 : i - cur === 2 ? 0.8 : 0.6);
</script>

<section aria-label="Tekst uz pjesmu" class="lw {mode}">
  {#if mode !== "fokus"}
    <div class="bar">
      <h2 class="label">Tekst <span class="where">{where}</span></h2>
      <span class="ctl">
        <button type="button" class="btn follow" class:on={follow} aria-pressed={follow} onclick={() => (follow = !follow)}>
          <span class="icon" aria-hidden="true">my_location</span>{follow ? "Prati pjesmu" : "Vrati na trenutni stih"}
        </button>
        <Tip label="Prati pjesmu" text="Prozor sam drži stih koji se pjeva na sredini. Kad sam skroluješ, praćenje stane, a ovo dugme ga vraća." />
        {#if onfix}
          <button type="button" class="btn follow" onclick={onfix}><span class="icon" aria-hidden="true">edit</span>Ispravi ovdje</button>
          <Tip label="Ispravi ovdje" text="Otvara editor na ovom stihu i vremenu. Kad ispraviš akord ili riječ, „Nazad u player“ vraća tačno ovdje." />
        {/if}
      </span>
    </div>
    {#if notice}
      <!-- program je sam popravio oštećena vremena riječi (tools/rijeci.py); obavijest, ne greška -->
      <div class="notice" role="status">
        <span class="icon" aria-hidden="true">{noticeIcon(notice)}</span>
        <p>{noticeText(notice)}</p>
        <button type="button" class="btn ok" onclick={() => onnoticeclose?.()}>U redu</button>
      </div>
    {/if}
    {#if data.chords_source === "prijedlog"}
      <!-- tekst iz pripreme, prije pregleda (spec 2026-12-11-dodaj-tekst); nestaje kad se nacrt spremi -->
      <div class="notice" role="status">
        <span class="icon" aria-hidden="true">info</span>
        <p>Tekst i akordi iznad riječi su prijedlog programa, još ih nisi pregledao.</p>
        <a class="btn ok" href={href({ name: "editor", id: data.id })}>Pregledaj u editoru</a>
      </div>
    {/if}
  {/if}
  <div class="rows" bind:this={box} style:height={height ? `${height}px` : null} role="region" aria-label="Tekst pjesme" aria-live="off">
    {#each lines as l, i (i)}
      <button type="button" data-lyric-row bind:this={rows[i]} class="row" class:cur={i === cur} aria-current={i === cur ? "true" : undefined}
        style:opacity={opacity(i)} onclick={() => jump(l)}>
        {#if l.first}<span class="head">{l.name}</span>{/if}
        {#if l.bars}
          <span class="bars">
            {#each l.chords as c}<span class="bar-ch" class:on={c.chord !== null && c.chord === playing} class:flag={c.flag}>{c.label}</span>{/each}
          </span>
        {:else}
          <span class="words">
            {#each l.words as w, k}
              {@const above = l.chords.filter((c) => c.word === k)}
              <span class="w">
                <span class="chs">
                  {#each above as c}
                    <span class="ch" class:on={c.chord !== null && c.chord === playing} class:flag={c.flag}>{c.label}</span>
                    {#if c.flag}<span class="q" aria-label="nesiguran akord">?</span>{/if}
                  {/each}
                </span>
                <span class="tx {wordState(l, i, k)}">{w.text}</span>
              </span>
            {/each}
          </span>
        {/if}
      </button>
    {/each}
  </div>
</section>

<style>
  .lw { padding: 14px 18px 16px; border-radius: 10px; border: 1px solid var(--line); display: flex; flex-direction: column; gap: 10px; }
  .lw.fokus { padding: 0; border: 0; }
  .bar { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; }
  .where { font-weight: 400; text-transform: none; letter-spacing: 0; margin-left: 6px; }
  .ctl { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; }
  .follow { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; }
  .follow .icon { font-size: 20px; }
  .follow.on { border-color: var(--text); }
  .notice { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; padding: 10px 12px 10px 14px; border-radius: 8px;
    background: var(--panel); border: 1px solid var(--line); }
  .notice .icon { color: var(--muted); }
  .notice p { margin: 0; flex: 1 1 520px; font-size: 14px; color: var(--text); }
  .notice .ok { min-height: 40px; }
  .rows { position: relative; display: flex; flex-direction: column; gap: 2px; overflow-y: auto; overscroll-behavior: contain; }
  .row { display: flex; flex-direction: column; align-items: flex-start; gap: 2px; width: 100%; box-sizing: border-box; flex: none;
    text-align: left; font: inherit; color: inherit; cursor: pointer; padding: 6px 14px; border-radius: 10px;
    background: transparent; border: 1px solid transparent; transition: opacity .2s; }
  .row.cur { background: var(--panel); border-color: var(--line); }
  .head { font: 700 11px var(--f-body); text-transform: uppercase; letter-spacing: .14em; color: var(--muted); margin-bottom: 2px; }
  .words { display: flex; flex-wrap: wrap; align-items: flex-end; column-gap: 14px; row-gap: 4px; }
  .w { display: inline-flex; flex-direction: column; align-items: flex-start; }
  .chs { display: inline-flex; align-items: center; gap: 3px; min-height: 24px; font: 700 20px/1.15 var(--f-head); }
  .ch { padding: 0 5px; margin-left: -5px; border-radius: 5px; color: var(--text); }
  .ch.on { background: var(--chord-now); color: var(--bg); }
  .ch.flag { outline: 1.5px dashed var(--muted); outline-offset: 1px; }
  .q { display: inline-flex; align-items: center; justify-content: center; width: 16px; height: 16px; border-radius: 50%;
    border: 1.5px dashed var(--text); color: var(--text); font: 700 11px var(--f-body); }
  .tx { padding: 0 4px; margin-left: -4px; border-radius: 5px; font-size: 22px; line-height: 1.25; color: var(--text); white-space: pre; }
  .cur .tx { font-size: 28px; }
  .tx.sung { color: var(--accent); }
  .tx.now { background: var(--accent); color: var(--bg); }
  .bars { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .bar-ch { display: inline-flex; align-items: center; justify-content: center; min-width: 56px; padding: 2px 10px; border-radius: 6px;
    border: 1px solid var(--line); font: 700 20px/1.2 var(--f-head); color: var(--text); }
  .bar-ch.on { background: var(--chord-now); border-color: var(--chord-now); color: var(--bg); }
  .bar-ch.flag { border-style: dashed; }
  /* vrat sakriven: više redova, malo veća slova */
  .bez_vrata .chs { font-size: 22px; min-height: 26px; }
  .bez_vrata .tx { font-size: 24px; }
  .bez_vrata .cur .tx { font-size: 30px; }
  /* Fokus: krupno */
  .fokus .row { padding: 8px 18px; }
  .fokus .head { font-size: 12px; }
  .fokus .words { column-gap: 20px; }
  .fokus .chs { font-size: 28px; min-height: 32px; }
  .fokus .tx { font-size: 32px; }
  .fokus .cur .tx { font-size: 46px; }
  .fokus .bar-ch { font-size: 28px; min-width: 72px; }
  @media (prefers-reduced-motion: reduce) { .row { transition: none; } }
</style>
