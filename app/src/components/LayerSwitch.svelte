<script lang="ts">
  // Prekidač slojeva vrata i taba; slojeve nabraja lib/player/layers.ts.
  import type { Layer } from "../lib/types";
  import { LAYERS, type LayerDef } from "../lib/player/layers";
  let { layer, onchange, big = false, layers = LAYERS }: {
    layer: Layer; onchange: (l: Layer) => void; big?: boolean; layers?: readonly LayerDef[];
  } = $props();
</script>

<div class="switch" class:big role="group" aria-label="Šta prikazati na vratu i u tabu">
  {#each layers as l (l.id)}
    <button type="button" aria-pressed={layer === l.id} onclick={() => onchange(l.id)}>{l.naziv}</button>
  {/each}
</div>

<style>
  .switch { display: inline-flex; gap: 4px; padding: 4px; border: 1px solid var(--line); border-radius: 10px; }
  button { min-height: 40px; padding: 0 16px; border: none; border-radius: 7px; font: 600 14px var(--f-body); cursor: pointer;
    background: transparent; color: var(--text); }
  button[aria-pressed="true"] { background: var(--text); color: var(--bg); }
  .big button { min-height: 44px; padding: 0 20px; font-size: 16px; }
</style>
