<script lang="ts">
  // „Dodaj tekst“ poslije analize (admin, spec 2026-12-11-dodaj-tekst): zalijepljen tekst postaje akordi.txt bez
  // akorada, pa posao `tekst` nađe vremena riječi i stavi akorde iznad riječi. Greška ostaje u prozoru, tekst se ne briše.
  import Modal from "./editor/Modal.svelte";
  import * as api from "../lib/api";
  import type { Job } from "../lib/types";

  let { id, open, onclose, onstarted }: {
    id: string; open: boolean; onclose: () => void; onstarted: (job: Job) => void;
  } = $props();

  let text = $state("");
  let error = $state("");
  let busy = $state(false);
  let field: HTMLTextAreaElement | undefined = $state();
  $effect(() => { if (open) setTimeout(() => field?.focus()); });

  async function start() {
    busy = true;
    error = "";
    try {
      await api.reviewPost(id, "tekst", { text });
      const job = await api.startJob(id, "tekst");
      text = "";
      onstarted(job);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

<Modal {open} label="Dodaj tekst" oncancel={onclose}>
  <h2>Dodaj tekst</h2>
  <p class="muted">Zalijepi tekst stih po stih. Program nađe kad se pjeva svaka riječ i stavi akorde iznad riječi. Traje nekoliko minuta.</p>
  <textarea bind:this={field} bind:value={text} wrap="off" spellcheck="false" aria-label="Tekst pjesme"
    placeholder="[Strofa 1]&#10;Prvi stih&#10;Drugi stih"></textarea>
  {#if error}<p class="err" role="alert">{error}</p>{/if}
  <div class="row">
    <button class="btn" type="button" onclick={onclose}>Otkaži</button>
    <button class="btn pri" type="button" disabled={!text.trim() || busy} onclick={start}>
      <span class="icon" aria-hidden="true">lyrics</span>{busy ? "Pokrećem…" : "Poravnaj s vokalom"}</button>
  </div>
</Modal>

<style>
  h2 { font-family: var(--f-head); font-size: 28px; margin: 0 0 6px; letter-spacing: .04em; }
  .muted { color: var(--muted); }
  textarea { display: block; box-sizing: border-box; width: 100%; min-width: min(400px, 70vw); height: 300px; margin: 0 0 14px; padding: 10px 12px;
    border-radius: 8px; border: 1px solid var(--line); background: var(--bg); color: var(--text); font: 15px/1.5 var(--f-body, inherit); resize: vertical; }
  textarea:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; }
  .btn { min-height: 44px; display: inline-flex; align-items: center; gap: 8px; }
  .err { color: var(--err); }
</style>
