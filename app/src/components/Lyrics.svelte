<script lang="ts">
  // Stih koji se svira (veliko) i sljedeći (manje); akord koji svira je istaknut.
  import type { ChartSection } from "../lib/types";
  import { segments, type TokenRef } from "../lib/player/lyrics";

  let { lines, active, focus = false }: { lines: ChartSection[]; active: TokenRef | null; focus?: boolean } = $props();
  let shown: [number, number] = $state([0, 0]);
  $effect(() => { if (active) shown = active.line; });

  const cur = $derived(lines[shown[0]]?.lines[shown[1]]);
  const next = $derived.by(() => {
    const [si, li] = shown;
    if (lines[si]?.lines[li + 1]) return lines[si].lines[li + 1];
    for (let s = si + 1; s < lines.length; s++) if (lines[s].lines.length) return lines[s].lines[0];
    return null;
  });
  const where = $derived(lines[shown[0]] ? `${lines[shown[0]].name}, stih ${shown[1] + 1} od ${lines[shown[0]].lines.length}` : "");
  const isActive = (k: number | null) => active !== null && k === active.k && active.line[0] === shown[0] && active.line[1] === shown[1];
</script>

<section aria-label="Tekst" class="lyrics" class:focus>
  {#if !focus}<h2 class="label">Tekst <span class="where">{where}</span></h2>{/if}
  {#if cur}
    <p class="line big">
      {#each segments(cur) as seg}
        <span class="seg" class:on={isActive(seg.k)}><span class="ch">{seg.chord}</span><span class="tx">{seg.text || " "}</span></span>
      {/each}
    </p>
  {/if}
  {#if next}
    <p class="line small">
      {#each segments(next) as seg}
        <span class="seg"><span class="ch">{seg.chord}</span><span class="tx">{seg.text || " "}</span></span>
      {/each}
    </p>
  {/if}
</section>

<style>
  .lyrics { padding: 14px 18px; border-radius: 10px; background: var(--panel); display: flex; flex-direction: column; gap: 10px; }
  .where { font-weight: 400; text-transform: none; letter-spacing: 0; margin-left: 6px; }
  .line { margin: 0; display: flex; flex-wrap: wrap; align-items: flex-end; white-space: pre; }
  .seg { display: inline-flex; flex-direction: column; }
  .ch { font-family: var(--f-head); font-weight: 700; line-height: 1.1; padding-right: 8px; }
  .big .ch { font-size: 22px; min-height: 24px; }
  .big .tx { font-size: 32px; line-height: 1.2; }
  .small .ch { font-size: 16px; min-height: 18px; }
  .small .tx { font-size: 20px; line-height: 1.2; color: var(--muted); }
  .seg.on .ch, .seg.on .tx { color: var(--accent); }
  .focus { background: transparent; padding: 0; }
  .focus .big .ch { font-size: 28px; min-height: 30px; }
  .focus .big .tx { font-size: 44px; }
  .focus .small .tx { font-size: 26px; }
</style>
