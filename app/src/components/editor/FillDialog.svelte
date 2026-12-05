<script lang="ts">
  // Cijeli tekst pjesme: server prepozna stihove koji već postoje i upiše ostale u prazna mjesta „…“.
  import Modal from "./Modal.svelte";
  let { open, onfill, onclose }: { open: boolean; onfill: (lyrics: string) => void; onclose: () => void } = $props();
  let lyrics = $state("");
  let area: HTMLTextAreaElement | undefined = $state();
  $effect(() => { if (open) area?.focus(); });
</script>

<Modal {open} wide label="Cijeli tekst pjesme" oncancel={onclose}>
  <p class="label">Cijeli tekst pjesme</p>
  <p class="muted hint">Zalijepi tekst redom, stih po stih (prazni redovi, nazivi dijelova i redovi akorada se preskaču). Stihovi koji su već u editoru se prepoznaju, a ostali popune prazna mjesta „…“ redom kojim dolaze.</p>
  <textarea bind:this={area} bind:value={lyrics} wrap="off" spellcheck="false" aria-label="Cijeli tekst pjesme"></textarea>
  <div class="row">
    <button type="button" class="btn" onclick={onclose}>Odustani</button>
    <button type="button" class="btn pri" disabled={!lyrics.trim()} onclick={() => onfill(lyrics)}>Rasporedi</button>
  </div>
</Modal>

<style>
  .hint { font-size: 13px; }
  textarea { width: 100%; height: 50vh; margin: 0 0 12px; resize: vertical; box-sizing: border-box; padding: 10px 12px;
    background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px/1.5 var(--f-mono); }
</style>
