<script lang="ts">
  // Bočni paneli pogleda „Uz pjesmu“ (platno PjevanjeEditor): nesigurni akordi, riječi za provjeru i kratko uputstvo.
  import type { ReviewStore } from "../../lib/review/store.svelte";
  import { lineLabel, timedLines } from "../../lib/player/lyrics";
  import { chordOptions, nextToCheck, textSummary } from "../../lib/review/uzpjesmu";

  let { store, onlisten, onshow }: { store: ReviewStore; onlisten: (t: number) => void; onshow: (chordIdx: number) => void } = $props();

  const data = $derived(store.data!);
  const lines = $derived(timedLines(data));
  const unsure = $derived(data.chords.flatMap((c, i) => (c.flag && !c.confirmed && c.c !== "X" ? [i] : [])));
  const first = $derived.by(() => {
    const i = unsure[0];
    if (i === undefined) return null;
    const c = data.chords[i], o = chordOptions(c.c);
    for (const [li, l] of lines.entries()) {
      const t = l.chords.find((x) => x.chord === i);
      if (t) {
        const where = lineLabel(lines, li) + (t.word !== null ? `, iznad „${l.words[t.word].text}“` : "");
        return { i, c, ask: o.length > 1 ? `${o[0]} ili ${o[1]}?` : `${c.c}?`, where };
      }
    }
    return { i, c, ask: `${c.c}?`, where: "" };
  });
  const sum = $derived(textSummary(lines));
  let checked = $state(-1); // zadnji stih na koji je „Sljedeći za provjeru“ skočio
  const vokal = $derived(data.words_vokal === "glavni" ? "glavni vokal" : data.words_vokal === "cijeli" ? "cijeli vokal" : null);

  function nextLine() {
    const i = nextToCheck(lines, checked);
    if (i === null) return;
    checked = i;
    onlisten(lines[i].s);
  }

  function confirmFirst() {
    if (!first) return;
    data.chords[first.i].confirmed = true;
    store.touch();
  }
</script>

<section class="panel box" aria-label="Nesigurni akordi">
  <h2 class="label">Nesigurni akordi <span class="n">{unsure.length}</span></h2>
  {#if first}
    <p><b class="ask">{first.ask}</b> <span class="muted">{first.where}</span></p>
    <div class="row">
      <button type="button" class="btn" onclick={() => onlisten(first.c.s)}><span class="icon" aria-hidden="true">volume_up</span>Poslušaj</button>
      <button type="button" class="btn" onclick={() => onshow(first.i)}>Pokaži u tekstu</button>
      <button type="button" class="btn" onclick={confirmFirst}>Potvrdi</button>
    </div>
  {:else}
    <p class="muted">Svi akordi su provjereni.</p>
  {/if}
</section>

<section class="panel box" aria-label="Stanje teksta">
  <h2 class="label">Stanje teksta</h2>
  <dl class="sum">
    <div><dt>Poravnato</dt><dd>{sum.poravnato}</dd></div>
    <div><dt>? Provjeri</dt><dd>{sum.provjeri}</dd></div>
    <div><dt>Iz kucanja</dt><dd>{sum.kucnuto}</dd></div>
    <div><dt>Čeka</dt><dd>{sum.ceka}</dd></div>
  </dl>
  <p class="soft">Stihovi po vremenu riječi. „Provjeri“: tačkasto podvučene riječi, poravnanje nije sigurno. „Iz kucanja“: vrijeme ima samo početak stiha (kucanje ili .lrc), riječi su procjena.{#if vokal} Vremena su iz poravnanja s trakom: {vokal}.{/if}</p>
  {#if sum.provjeri + sum.ceka > 0}
    <div class="row"><button type="button" class="btn" onclick={nextLine}><span class="icon" aria-hidden="true">skip_next</span>Sljedeći za provjeru</button></div>
  {/if}
</section>

<section class="box how" aria-label="Kako">
  <h2 class="label">Kako</h2>
  <p>Klik na akord: izmijeni, pomjeri ili obriši.</p>
  <p>Klik na riječ: ispravi tekst, pomjeri početak ili dodaj akord. „+“ iznad riječi bez akorda dodaje akord.</p>
  <p>Klik na takt u instrumentalu mijenja akord tog takta.</p>
  <p>Isto se vidi u pogledima Tekst i Precizno.</p>
</section>

<style>
  .box { padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  .box p { margin: 0; font-size: 14px; }
  .how { border: 1px solid var(--line); border-radius: 10px; gap: 6px; }
  .how p, .soft { color: var(--muted); }
  .sum { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; margin: 0; }
  .sum div { display: flex; flex-direction: column; gap: 2px; }
  .sum dt { font-size: 12px; color: var(--muted); }
  .sum dd { margin: 0; font-family: var(--f-head); font-size: 22px; }
  .n { font-weight: 400; letter-spacing: 0; text-transform: none; }
  .ask { font-family: var(--f-head); font-size: 22px; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; }
  .btn { min-height: 40px; display: inline-flex; align-items: center; gap: 6px; }
  .btn .icon { font-size: 20px; }
</style>
