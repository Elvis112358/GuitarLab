<script lang="ts">
  // Objava verzije na server: akordi (i tekst iz pregleda) po taktovima; audio i trake ostaju na računaru.
  import * as api from "../lib/api";
  import { objavaText } from "../lib/nalog";
  import type { Nalog, Objava } from "../lib/types";

  let { id }: { id: string } = $props();

  let nalog = $state<Nalog | null>(null);
  let stanje = $state<Objava>({ version_id: null });
  let open = $state(false);
  let javno = $state(false);
  let tekstJavno = $state(true);
  let busy = $state(false);
  let error = $state("");
  let warnings = $state<string[]>([]);

  $effect(() => {
    const songId = id;
    api.nalog().then((n) => (nalog = n)).catch(() => (nalog = null));
    api.objava(songId).then((o) => {
      stanje = o;
      if (o.version_id !== null) {  // ponovna objava zadrži vidljivost koju je verzija već imala
        javno = o.javno ?? false;
        tekstJavno = o.tekst_javno ?? true;
      }
    }).catch(() => {});
  });

  async function publish() {
    busy = true; error = ""; warnings = [];
    try {
      const r = await api.objavi(id, { javno, tekst_javno: tekstJavno });
      stanje = r;
      warnings = r.upozorenja ?? [];
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if nalog?.server}
  <div class="objava">
    <button class="btn" type="button" aria-expanded={open} onclick={() => (open = !open)}>
      <span class="material-symbols-rounded" aria-hidden="true">cloud_upload</span>Objavi
    </button>
    {#if open}
      <div class="panel" role="group" aria-label="Objava verzije">
        <p class="muted">{objavaText(stanje)}{#if stanje.url} · <a href={stanje.url} target="_blank" rel="noopener">otvori na webu</a>{/if}</p>
        {#if !nalog.prijavljen}
          <p>Prvo poveži nalog (gore desno).</p>
        {:else}
          <label><input type="checkbox" bind:checked={javno} /> Javno, u Zajednici</label>
          <label><input type="checkbox" bind:checked={tekstJavno} /> Tekst pjesme javno</label>
          <p class="muted small">Šalju se akordi po taktovima i tekst. Audio i trake ostaju na ovom računaru.</p>
          <button class="btn pri" type="button" disabled={busy} onclick={publish}>
            {busy ? "Šaljem…" : stanje.version_id === null ? "Objavi verziju" : "Objavi novu reviziju"}
          </button>
        {/if}
        {#each warnings as w}<p class="warn" role="status">{w}</p>{/each}
        {#if error}<p class="error" role="alert">{error}</p>{/if}
      </div>
    {/if}
  </div>
{/if}

<style>
  .objava { display: grid; gap: 8px; justify-items: start; }
  .btn { min-height: 44px; display: inline-flex; align-items: center; gap: 6px; }
  .panel {
    width: min(340px, calc(100vw - 32px));
    display: grid; gap: 10px; padding: 16px; border-radius: 10px; background: var(--panel); border: 1px solid var(--line);
  }
  label { display: flex; gap: 8px; align-items: center; min-height: 32px; }
  .small { font-size: 13px; }
  .warn { color: var(--muted); }
  .error { color: var(--err); }
</style>
