<script lang="ts">
  import type { Chord } from "../lib/types";
  import { shapeFor } from "../lib/player/shapes";
  import ChordDiagram from "./ChordDiagram.svelte";

  let { chord, big = false, when, dim = 1 }: { chord: Chord; big?: boolean; when: string; dim?: number } = $props();
  const shape = $derived(shapeFor(chord.c));
  const hint = $derived(chord.flag ? "nesiguran, provjeri u editoru"
    : !shape ? "" : shape.barre ? `barre na ${shape.barre}. pragu` : "otvoreni hvat");
</script>

{#if big}
  <div class="card big">
    <div>
      <p class="muted sm">Sada</p>
      <p class="name big">{chord.c}{#if chord.flag}<span class="q" title="Nesiguran akord: poslušaj i provjeri">?</span>{/if}</p>
      {#if hint}<p class="muted">{hint}</p>{/if}
      <p class="left">{when}</p>
    </div>
    <ChordDiagram label={chord.c} width={150} />
  </div>
{:else}
  <div class="card" class:flag={chord.flag} style:opacity={dim}>
    <p class="row"><span class="name">{chord.c}{#if chord.flag}<span class="q" title="Nesiguran akord: poslušaj i provjeri">?</span>{/if}</span>
      <span class="muted sm">{when}</span></p>
    {#if hint}<p class="muted sm hint">{hint}</p>{/if}
    <ChordDiagram label={chord.c} width={104} />
  </div>
{/if}

<style>
  p { margin: 0; }
  .card { padding: 10px 12px; border-radius: 10px; border: 1px solid var(--line); min-width: 0; }
  .card.flag { border: 1.5px dashed var(--muted); }
  .card.big { flex: none; padding: 14px 18px 12px; border: 2px solid var(--accent); background: var(--panel); display: flex; gap: 16px; align-items: center; }
  .name { font-family: var(--f-head); font-weight: 700; font-size: 32px; line-height: 1; }
  .name.big { font-size: 64px; }
  .row { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
  .sm { font-size: 13px; }
  .hint { margin: 2px 0 6px; }
  .left { margin-top: 10px; font-variant-numeric: tabular-nums; font-weight: 600; }
  .q { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; margin-left: 4px; border-radius: 50%;
    border: 1.5px dashed var(--text); font: 700 13px var(--f-body); vertical-align: 4px; }
  .card.big .q { vertical-align: 24px; }
</style>
