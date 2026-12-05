<script lang="ts">
  import Modal from "./Modal.svelte";
  import { isInstrumental } from "../../lib/review/timeline";
  let { section, suggested, onsolo, onclose }: {
    section: { sec: number; name: string } | null; suggested: boolean; onsolo: (solo: boolean) => void; onclose: () => void;
  } = $props();
  const solo = $derived(section ? isInstrumental(section.name) : false);
  const locked = $derived(!!section && solo && !section.name.startsWith("Solo · "));
</script>

<Modal open={section !== null} label={section?.name ?? "Dio"} oncancel={onclose}>
  <p class="label">{section?.name}</p>
  <p>{solo ? "Ovo je instrumentalni dio: nema stihova. Ako se ipak pjeva, skini oznaku pa se stihovi vrate."
    : suggested ? "Model u ovom dijelu skoro ne čuje pjevanje. Ako je to solo, označi ga: stihovi iz njega idu u sljedeće dijelove."
    : "Ako se u ovom dijelu ne pjeva (solo, instrumental), označi ga: stihovi iz njega idu u sljedeće dijelove."}
    {#if locked} Ovaj naziv preimenuj u editoru.{/if}</p>
  <p class="muted hint">Dužinu dijela mijenjaš povlačenjem lijeve ili desne ivice oznake dijela na traci; granica se lijepi za početak akorda. Prije upisa sve vidiš u editoru.</p>
  <div class="row">
    <button type="button" class="btn" onclick={onclose}>Zatvori</button>
    <button type="button" class="btn pri" disabled={locked} onclick={() => onsolo(!solo)}>{solo ? "Skini oznaku solo" : "Označi kao solo"}</button>
  </div>
</Modal>

<style>.hint { font-size: 13px; }</style>
