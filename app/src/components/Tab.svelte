<script lang="ts">
  // Tab koji teče: 6 linija (e gore), brojevi pragova izabranog sloja, nazivi akorada iznad. Stavke se računaju po
  // stranici (lib/player/tab.ts tabPage), a uz vrijeme se pomjera samo jedna grupa, da crtanje ostane jeftino.
  import type { Chord, Layer, Note } from "../lib/types";
  import { tabItems, tabPage, ZOOMS } from "../lib/player/tab";
  import { layerDef } from "../lib/player/layers";

  let { layer, chords, notes, beats, time, onseek, dimBelow = 0 }: {
    layer: Layer; chords: Chord[]; notes: Note[]; beats: number[]; time: number; onseek: (t: number) => void;
    dimBelow?: number;
  } = $props();

  const W = 1000, NOW = 250, TOP = 56, GAP = 26;
  let zoom = $state(1); // indeks u ZOOMS
  const win = $derived(ZOOMS[zoom]);
  const page = $derived(Math.floor(time / win));
  const shown = $derived.by(() => {
    const { t0, t1 } = tabPage(page * win, win);
    return tabItems(layer, { chords, notes, beats, dimBelow }, t0, t1);
  });
  const pxs = $derived(W / win);
  const strY = (s: number) => TOP + GAP * (5 - s);
  const color = $derived(layerDef(layer).boja ?? "var(--text)");
  const naziv = $derived(layerDef(layer).naziv.toLowerCase());

  let svg: SVGSVGElement;
  function seekAt(e: MouseEvent) {
    const r = svg.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    onseek(Math.max(0, time + (x - NOW) / pxs));
  }
</script>

<section class="tab" aria-label="Tab">
  <div class="bar">
    <h2 class="label">Tab</h2>
    <button class="btn icon-btn" type="button" aria-label="Približi" disabled={zoom === 0} onclick={() => (zoom -= 1)}>
      <span class="icon" aria-hidden="true">zoom_in</span></button>
    <button class="btn icon-btn" type="button" aria-label="Udalji" disabled={zoom === ZOOMS.length - 1} onclick={() => (zoom += 1)}>
      <span class="icon" aria-hidden="true">zoom_out</span></button>
  </div>
  <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
  <svg bind:this={svg} viewBox="0 0 {W} {TOP + GAP * 5 + 20}" role="img"
    aria-label="Tab koji teče, {naziv}" onclick={seekAt}>
    {#each [0, 1, 2, 3, 4, 5] as s}
      <line x1="0" x2={W} y1={strY(s)} y2={strY(s)} stroke="var(--line)" stroke-width="1.5" />
    {/each}
    <g transform="translate({NOW - time * pxs} 0)">
      {#each shown.labels as l}
        <text x={l.t * pxs} y="24" font-family="var(--f-head)" font-size="22" font-weight="700" fill="var(--text)">{l.text}{l.flag ? " ?" : ""}</text>
        <line x1={l.t * pxs} x2={l.t * pxs} y1="32" y2={strY(0) + 6} stroke="var(--line)" stroke-dasharray="3 4" />
      {/each}
      {#each shown.items as it}
        <rect x={it.t * pxs - 4 - it.text.length * 4} y={strY(it.str) - 9} width={8 + it.text.length * 8} height="18" fill="var(--panel)" />
        <text x={it.t * pxs} y={strY(it.str) + 5} text-anchor="middle" font-family="var(--f-mono)" font-size="15" font-weight="600"
          fill={color} class:dim={it.dim}>{it.text}</text>
      {/each}
    </g>
    <line x1={NOW} x2={NOW} y1="4" y2={strY(0) + 12} stroke="var(--accent)" stroke-width="2" />
  </svg>
</section>

<style>
  .dim { opacity: 0.35; }
  .tab { display: flex; flex-direction: column; gap: 10px; padding: 14px 18px; border-radius: 10px; background: var(--panel); }
  .bar { display: flex; align-items: center; gap: 8px; }
  .bar .label { margin-right: auto; }
  .icon-btn { min-width: 44px; min-height: 44px; padding: 0; display: inline-flex; align-items: center; justify-content: center; }
  svg { width: 100%; display: block; cursor: pointer; overflow: hidden; }
</style>
