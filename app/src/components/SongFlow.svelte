<script lang="ts">
  import type { Section } from "../lib/types";
  import { mmss } from "../lib/player/format";
  let { sections, time, onseek }: { sections: Section[]; time: number; onseek: (t: number) => void } = $props();
</script>

{#if sections.length}
  <section aria-label="Tok pjesme" class="flow">
    <h2 class="label">Tok pjesme</h2>
    <div class="row">
      {#each sections as s}
        {@const on = s.s <= time && time < s.e}
        <button type="button" class:on style:flex="{Math.max(1, s.e - s.s)} 1 0" aria-current={on ? "true" : undefined} onclick={() => onseek(s.s)}>
          <span class="n">{s.name}</span><span class="t">{mmss(s.s)}</span>
        </button>
      {/each}
    </div>
  </section>
{/if}

<style>
  .flow { display: flex; flex-direction: column; gap: 8px; }
  .row { display: flex; gap: 4px; }
  button { min-width: 0; padding: 10px 10px 8px; border-radius: 6px; text-align: left; cursor: pointer; background: var(--panel); border: 1px solid var(--line); }
  button.on { background: var(--text); color: var(--bg); border-color: var(--text); }
  .n { display: block; font-weight: 600; font-size: 14px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .t { display: block; font-size: 12px; color: var(--muted); font-variant-numeric: tabular-nums; }
  button.on .t { color: #4a5558; }
</style>
