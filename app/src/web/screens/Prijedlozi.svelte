<script lang="ts">
  // Prijedlozi na čekanju na mojim verzijama (usvajam/odbijam) i moji prijedlozi sa statusom.
  import { message, refreshCounts, server } from "../state.svelte";
  import type { Prijedlog } from "../types";

  let data = $state<{ na_cekanju: Prijedlog[]; moji: Prijedlog[] } | null>(null);
  let error = $state("");
  let notice = $state("");
  let busy = $state(false);

  async function load() {
    try {
      data = await server.call("GET", "/api/my/proposals");
      error = "";
    } catch (e) {
      error = message(e);
    }
  }
  $effect(() => { load(); });

  async function decide(p: Prijedlog, ok: boolean) {
    busy = true; notice = "";
    try {
      await server.call("POST", `/api/proposals/${p.id}/${ok ? "usvoji" : "odbij"}`, ok ? undefined : {});
      notice = ok ? "Prijedlog je usvojen (nova revizija)." : "Prijedlog je odbijen.";
    } catch (e) {
      notice = message(e);
    } finally {
      busy = false;
      await load();
      refreshCounts();
    }
  }

  const STATUS: Record<Prijedlog["status"], string> = { na_cekanju: "na čekanju", usvojen: "usvojen", odbijen: "odbijen" };
  const song = (p: Prijedlog) => (p.pjesma ? `${p.pjesma.naziv} · ${p.pjesma.izvodjac}` : `Verzija ${p.verzija}`);
</script>

<h1>Prijedlozi</h1>
{#if notice}<p class="notice" role="status">{notice}</p>{/if}
{#if error}
  <p class="error" role="alert">{error}</p>
{:else if !data}
  <p class="muted" role="status">Učitavam…</p>
{:else}
  <section>
    <h2 class="label">Na čekanju na mojim verzijama ({data.na_cekanju.length})</h2>
    {#if !data.na_cekanju.length}<p class="muted">Nema prijedloga na čekanju.</p>{/if}
    {#each data.na_cekanju as p (p.id)}
      <article class="panel prop">
        <p><a href="#/verzija/{p.verzija}"><strong>{song(p)}</strong></a> · dio {p.dio + 1}, takt {p.takt + 1} · {p.autor?.ime ?? "?"}</p>
        <p><s>{p.stari.join(" ") || "–"}</s> → <strong class="new">{p.novi.join(" ")}</strong></p>
        {#if p.obrazlozenje}<p class="muted">{p.obrazlozenje}</p>{/if}
        <div class="row">
          <button class="btn pri" type="button" disabled={busy} onclick={() => decide(p, true)}>Usvoji</button>
          <button class="btn" type="button" disabled={busy} onclick={() => decide(p, false)}>Odbij</button>
          <a href="#/verzija/{p.verzija}">Otvori verziju</a>
        </div>
      </article>
    {/each}
  </section>
  <section>
    <h2 class="label">Moji prijedlozi</h2>
    {#if !data.moji.length}<p class="muted">Još nema tvojih prijedloga.</p>{/if}
    {#each data.moji as p (p.id)}
      <article class="panel prop">
        <p><a href="#/verzija/{p.verzija}"><strong>{song(p)}</strong></a> · dio {p.dio + 1}, takt {p.takt + 1}
          · <span class="status {p.status}">{STATUS[p.status]}</span></p>
        <p><s>{p.stari.join(" ") || "–"}</s> → <strong class="new">{p.novi.join(" ")}</strong></p>
        {#if p.razlog}<p class="muted">{p.razlog}</p>{/if}
      </article>
    {/each}
  </section>
{/if}

<style>
  h1 { font-family: var(--f-head); font-size: 40px; margin: 0 0 16px; letter-spacing: .04em; }
  section { margin-bottom: 24px; display: grid; gap: 8px; max-width: 820px; }
  .prop { padding: 12px 16px; }
  .prop p { margin: 2px 0; }
  .new { color: var(--accent); }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; margin-top: 8px; }
  .status.usvojen { color: var(--ok); }
  .status.odbijen { color: var(--err); }
  .notice { padding: 8px 12px; border-left: 3px solid var(--accent); background: var(--panel); }
  .error { color: var(--err); }
</style>
