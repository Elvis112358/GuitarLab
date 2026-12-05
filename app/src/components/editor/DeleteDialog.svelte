<script lang="ts">
  import Modal from "./Modal.svelte";
  import { mmss } from "../../lib/player/format";
  import type { Chord } from "../../lib/types";
  let { chord, onyes, onclose }: { chord: Chord | null; onyes: () => void; onclose: () => void } = $props();
  let no: HTMLButtonElement | undefined = $state();
  $effect(() => { if (chord) queueMicrotask(() => no?.focus()); });
</script>

<Modal open={chord !== null} label="Brisanje akorda" oncancel={onclose}>
  <p>Akord {chord?.c} ({mmss(chord?.s ?? 0)}) je potvrđen. Želiš li ga ipak izbrisati?</p>
  <div class="row"><button type="button" class="btn" bind:this={no} onclick={onclose}>Odustani</button>
    <button type="button" class="btn danger" onclick={onyes}>Izbriši</button></div>
</Modal>
