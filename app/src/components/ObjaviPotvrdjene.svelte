<script lang="ts">
  // Samo admin: sve pjesme s potvrđenim akordima (bez mjerne pjesme) na server, javno i s tekstom, uz izvještaj.
  import * as api from "../lib/api";
  import { sistem } from "../lib/info.svelte";
  import { izvjestajGrupe, potvrdjeneLabel } from "../lib/nalog";
  import type { Nalog, PotvrdjeneIzvjestaj, PotvrdjeneStanje } from "../lib/types";

  let nalog = $state<Nalog | null>(null);
  let stanje = $state<PotvrdjeneStanje | null>(null);
  let izvjestaj = $state<PotvrdjeneIzvjestaj | null>(null);
  let busy = $state(false);
  let error = $state("");

  const admin = $derived(sistem.info?.nacin === "admin");

  async function load() {
    try { stanje = await api.potvrdjene(); } catch { stanje = null; }
  }

  $effect(() => {
    if (!admin) return;
    api.nalog().then((n) => { nalog = n; if (n.server) load(); }).catch(() => (nalog = null));
  });

  async function run() {
    busy = true; error = ""; izvjestaj = null;
    try {
      izvjestaj = await api.objaviPotvrdjene();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    } finally {
      busy = false;
      await load();
    }
  }
</script>

{#if admin && nalog?.server && stanje}
  <section class="panel box" aria-label="Objava potvrđenih pjesama">
    <div class="row">
      <div>
        <h2 class="label">Potvrđene pjesme na serveru</h2>
        <p class="muted small">Javno i s tekstom, preko tvog naloga. Mjerna pjesma se ne objavljuje.
          {#if stanje.bez_linka}{stanje.bez_linka} bez YouTube linka.{/if}</p>
      </div>
      {#if !stanje.prijavljen}
        <p class="muted">Prvo poveži nalog (gore desno).</p>
      {:else}
        <button class="btn pri" type="button" disabled={busy || stanje.nove + stanje.za_azuriranje === 0} onclick={run}>
          <span class="material-symbols-rounded" aria-hidden="true">cloud_upload</span>
          {busy ? "Šaljem…" : potvrdjeneLabel(stanje)}
        </button>
      {/if}
    </div>
    {#if izvjestaj}
      <div role="status">
        {#each izvjestajGrupe(izvjestaj) as g (g.naslov)}
          <p class="label">{g.naslov} ({g.pjesme.length})</p>
          <ul>{#each g.pjesme as p (p)}<li>{p}</li>{/each}</ul>
        {/each}
      </div>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .box { padding: 14px 16px; display: grid; gap: 10px; margin-bottom: 16px; }
  .row { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; }
  h2, p { margin: 0; }
  .btn { min-height: 44px; display: inline-flex; align-items: center; gap: 6px; }
  .small { font-size: 13px; }
  ul { margin: 4px 0 10px; padding-left: 20px; }
  .error { color: var(--err); }
</style>
