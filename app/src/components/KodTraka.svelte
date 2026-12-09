<script lang="ts">
  // Admin: na GitHubu je noviji kod. Povlačenje restartuje program; stranica čeka da se vrati pa se osvježi.
  import * as api from "../lib/api";
  import { kodPoruka } from "../lib/kod";
  import type { KodStanje } from "../lib/types";

  let stanje = $state<KodStanje | null>(null);
  let busy = $state(false);
  let error = $state("");
  let closed = $state("");  // zatvorena poruka; ista se više ne pokazuje dok program radi
  const poruka = $derived(stanje ? kodPoruka(stanje) : null);

  // Provjera pri otvaranju i kad se prozor vrati u fokus (GitHub server pita najviše jednom u 10 min).
  $effect(() => {
    const load = () => api.kod().then((s) => (stanje = s)).catch(() => (stanje = null));
    load();
    addEventListener("focus", load);
    return () => removeEventListener("focus", load);
  });

  async function waitAndReload() {
    const end = Date.now() + 120_000;
    await new Promise((r) => setTimeout(r, 2000));  // stari proces se gasi
    while (Date.now() < end) {
      try {
        if ((await fetch("/api/ping")).ok) return location.reload();
      } catch { /* program se još pokreće */ }
      await new Promise((r) => setTimeout(r, 1000));
    }
    busy = false;
    error = "Program se nije vratio; pokreni ga ponovo.";
  }

  async function pull() {
    busy = true;
    error = "";
    try {
      await api.povuciKod();
      await waitAndReload();
    } catch (e) {
      busy = false;
      error = e instanceof Error ? e.message : String(e);
    }
  }
</script>

{#if poruka && (busy || poruka.tekst !== closed)}
  <div class="traka" role="status">
    <span class="material-symbols-rounded" aria-hidden="true">{poruka.dugme ? "cloud_download" : "info"}</span>
    <span>{busy ? "Povlačim kod… program će se ponovo pokrenuti" : poruka.tekst}</span>
    {#if poruka.dugme}
      <button class="btn pri" type="button" disabled={busy} onclick={pull}>Povuci najnoviji kod</button>
    {/if}
    {#if error}<span class="error" role="alert">{error}</span>{/if}
    {#if !busy}
      <button class="btn close" type="button" aria-label="Zatvori obavještenje" onclick={() => (closed = poruka.tekst)}>
        <span class="material-symbols-rounded" aria-hidden="true">close</span>
      </button>
    {/if}
  </div>
{/if}

<style>
  .traka {
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; padding: 8px 32px;
    background: var(--panel); border-bottom: 1px solid var(--line);
  }
  .btn { min-height: 44px; }
  .error { color: var(--err); }
  .close { margin-left: auto; min-width: 44px; padding: 0; display: inline-grid; place-items: center; }
</style>
