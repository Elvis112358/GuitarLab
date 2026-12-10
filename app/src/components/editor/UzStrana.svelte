<script lang="ts">
  // Bočni paneli pogleda „Uz pjesmu“ (platno PjevanjeEditor): nesigurni akordi, riječi za provjeru i kratko uputstvo.
  import type { ReviewStore } from "../../lib/review/store.svelte";
  import { lineLabel, timedLines } from "../../lib/player/lyrics";
  import { chordOptions } from "../../lib/review/uzpjesmu";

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
  const low = $derived(lines.reduce((n, l) => n + l.words.filter((w) => w.low && !w.est).length, 0));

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

<section class="panel box" aria-label="Riječi za provjeru">
  <h2 class="label">Riječi za provjeru <span class="n">{low}</span></h2>
  <p class="soft">Tačkasto podvučene riječi: poravnanje s vokalom nije sigurno. Vide se samo u editoru, ne u playeru.</p>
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
  .n { font-weight: 400; letter-spacing: 0; text-transform: none; }
  .ask { font-family: var(--f-head); font-size: 22px; }
  .row { display: flex; flex-wrap: wrap; gap: 8px; }
  .btn { min-height: 40px; display: inline-flex; align-items: center; gap: 6px; }
  .btn .icon { font-size: 20px; }
</style>
