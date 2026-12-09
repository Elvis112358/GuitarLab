<script lang="ts">
  // „O programu“: verzija, način rada, commit (admin) i šta je novo po verzijama (GET /api/info).
  import Modal from "./editor/Modal.svelte";
  import { sistem } from "../lib/info.svelte";

  let { open, onclose }: { open: boolean; onclose: () => void } = $props();
  const info = $derived(sistem.info);
</script>

<Modal {open} label="O programu" oncancel={onclose}>
  {#if info}
    <h2>{info.nacin === "admin" ? "GuitarLab Admin" : "GuitarLab"} {info.verzija}</h2>
    {#if info.kod?.commit}
      <p class="muted">Kod: {info.kod.grana} · {info.kod.commit}</p>
    {/if}
    <ul class="izmjene" aria-label="Šta je novo">
      {#each info.izmjene as v (v.verzija)}
        <li>
          <h3>{v.verzija} <span class="muted">· {v.datum}</span></h3>
          <ul>{#each v.novo as n}<li>{n}</li>{/each}</ul>
        </li>
      {/each}
    </ul>
  {/if}
  <div class="row"><button class="btn" type="button" onclick={onclose}>Zatvori</button></div>
</Modal>

<style>
  h2 { font-family: var(--f-head); font-size: 28px; margin: 0 0 4px; letter-spacing: .04em; }
  h3 { font-size: 15px; margin: 12px 0 4px; }
  .muted { color: var(--muted); font-weight: 400; }
  .izmjene { list-style: none; padding: 0; margin: 0 0 16px; max-height: 50vh; overflow: auto; }
  .izmjene ul { margin: 0; padding-left: 20px; }
</style>
