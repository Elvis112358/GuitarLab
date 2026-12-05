<script lang="ts">
  // Nesigurni akordi (flag i nepotvrđeni) redom: Poslušaj od sekunde prije, Potvrdi, Sljedeći.
  import type { ReviewStore } from "../../lib/review/store.svelte";
  import { mmss } from "../../lib/player/format";

  let { store, onlisten, onreveal }: { store: ReviewStore; onlisten: (i: number) => void; onreveal: (i: number) => void } = $props();
  const open = $derived((store.data?.chords ?? []).map((c, i) => ({ c, i })).filter(({ c }) => c.flag && !c.confirmed));
  const current = $derived(open.find((o) => o.i === store.selected) ?? open[0]);
  const secName = (sec: number) => store.data?.lines[sec]?.name ?? "";

  function pick(i: number) { store.selected = i; onreveal(i); }
  function next() {
    if (!open.length) return;
    const after = open.find((o) => o.i > (current?.i ?? -1)) ?? open[0];
    pick(after.i);
  }
  function confirm() {
    if (!current) return;
    current.c.confirmed = true;
    store.touch();
    store.say(`Potvrđen ${current.c.c} (${mmss(current.c.s)}).`);
    next();
  }
</script>

<section class="panel box" aria-label="Nesigurni akordi">
  <h2 class="label">Nesigurni akordi <span>{open.length ? `${open.length} za provjeru` : "sve provjereno"}</span></h2>
  <p class="muted">Mjesta gdje analiza nije sigurna. Poslušaj, ispravi (dupli klik na akord) ili potvrdi. Potvrđen akord gubi oznaku.</p>
  {#if open.length}
    <ol>
      {#each open.slice(0, 12) as o}
        <li><button type="button" class:on={o.i === current?.i} onclick={() => pick(o.i)}>
          <b>{o.c.c}?</b><span class="muted">{secName(o.c.sec)}, {mmss(o.c.s)}</span></button></li>
      {/each}
    </ol>
    {#if open.length > 12}<p class="muted">… i još {open.length - 12}</p>{/if}
    <div class="row">
      <button class="btn" type="button" onclick={() => current && onlisten(current.i)}>Poslušaj</button>
      <button class="btn pri" type="button" onclick={confirm}>Potvrdi {current?.c.c}</button>
      <button class="btn" type="button" onclick={next}>Sljedeći</button>
    </div>
  {/if}
  {#if store.data?.warnings?.length}
    <ul class="warn">{#each store.data.warnings as w}<li>{w}</li>{/each}</ul>
  {/if}
</section>

<style>
  .box { padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  h2 span { font-weight: 400; text-transform: none; letter-spacing: 0; margin-left: 6px; }
  p { margin: 0; font-size: 14px; }
  ol { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 4px; }
  ol button { width: 100%; display: flex; gap: 10px; align-items: baseline; padding: 6px 8px; border-radius: 6px; border: 1px dashed transparent; background: transparent; cursor: pointer; text-align: left; }
  ol button.on { border-color: var(--muted); background: var(--panel-2); }
  b { font-family: var(--f-head); font-size: 20px; }
  .row { display: flex; flex-wrap: wrap; gap: 6px; }
  .warn { margin: 0; padding-left: 18px; color: var(--accent); font-size: 14px; }
</style>
