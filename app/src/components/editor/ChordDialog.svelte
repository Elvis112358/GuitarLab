<script lang="ts">
  import Modal from "./Modal.svelte";
  import { textShift, toneShiftLabel, transposeLabel } from "../../lib/review/messages";
  import { mmss } from "../../lib/player/format";
  import type { Chord } from "../../lib/types";

  let { chord, transpose, error = "", onsave, onclose }: {
    chord: Chord | null; transpose: number; error?: string; onsave: (label: string) => void; onclose: () => void;
  } = $props();
  let value = $state("");
  let input: HTMLInputElement | undefined = $state();
  $effect(() => { if (chord) { value = chord.c; queueMicrotask(() => input?.select()); } });
  const hint = $derived.by(() => {
    const v = value.trim(), sh = textShift(transpose);
    if (!v) return "";
    return sh ? `U akordi.txt se upisuje ${transposeLabel(v, sh)} (tekst je ${toneShiftLabel(sh)} u odnosu na snimak). Vrijeme ostaje, akord je potvrđen.`
      : `U akordi.txt se upisuje ${v}. Vrijeme ostaje, akord je potvrđen.`;
  });
</script>

<Modal open={chord !== null} label="Promijeni akord" oncancel={onclose}>
  <form onsubmit={(e) => { e.preventDefault(); if (value.trim()) onsave(value.trim()); }}>
    <p class="label">Promijeni akord {chord?.c} ({mmss(chord?.s ?? 0)})</p>
    <p><label for="chordInput">Akord kako se čuje na snimku</label>
      <input id="chordInput" bind:this={input} bind:value autocomplete="off" spellcheck="false" maxlength="12" /></p>
    <p class="muted hint">{hint}</p>
    <p class="err" role="alert">{error}</p>
    <div class="row"><button type="button" class="btn" onclick={onclose}>Odustani</button><button class="btn pri">Promijeni</button></div>
  </form>
</Modal>

<style>
  input { display: block; width: 100%; min-height: 48px; margin: 6px 0 0; padding: 0 12px; background: var(--bg); color: var(--text);
    border: 1px solid var(--line); border-radius: 8px; font: 800 26px var(--f-head); }
  .hint { font-size: 13px; }
  .err { color: var(--accent); min-height: 1.2em; }
</style>
