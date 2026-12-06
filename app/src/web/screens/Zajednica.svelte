<script lang="ts">
  // Zajednica: jedna kartica po pjesmi, poredano po najboljoj verziji; otvara se najbolja verzija.
  import { message, server } from "../state.svelte";
  import type { Kartica } from "../types";

  let q = $state("");
  let cards = $state<Kartica[] | null>(null);
  let error = $state("");
  let timer: ReturnType<typeof setTimeout> | undefined;

  async function load(text: string) {
    try {
      const r = await server.call<{ pjesme: Kartica[] }>("GET", `/api/songs?q=${encodeURIComponent(text)}`);
      cards = r.pjesme;
      error = "";
    } catch (e) {
      error = message(e);
    }
  }

  $effect(() => {
    const text = q;
    clearTimeout(timer);
    timer = setTimeout(() => load(text), text ? 250 : 0);
    return () => clearTimeout(timer);
  });
</script>

<section class="head">
  <div>
    <h1>Zajednica</h1>
    <p class="muted">Akordi s tekstom koje su korisnici obradili i objavili. Audio se ne dijeli: sviraš uz svoj snimak.</p>
  </div>
  <label class="search">
    <span class="icon" aria-hidden="true">search</span>
    <input type="search" placeholder="Traži po nazivu ili izvođaču" bind:value={q} aria-label="Traži pjesmu" />
  </label>
</section>

{#if error}
  <p class="error" role="alert">{error}</p>
{:else if cards === null}
  <p class="muted" role="status">Učitavam…</p>
{:else if !cards.length}
  <p class="muted">{q ? "Nema pjesama za tu pretragu." : "Još nema objavljenih pjesama."}</p>
{:else}
  <ul class="cards">
    {#each cards as c (c.id)}
      <li class="panel card">
        <a class="title" href="#/verzija/{c.verzija_id}">
          <strong>{c.naziv}</strong>
          <span class="muted">{c.izvodjac}</span>
        </a>
        <div class="meta">
          <span class="chip"><span class="icon" aria-hidden="true">thumb_up</span>{c.glasova}</span>
          {#if c.verzija > 1}<a href="#/pjesma/{c.id}">još {c.verzija - 1} {c.verzija - 1 === 1 ? "verzija" : "verzije"}</a>{/if}
        </div>
      </li>
    {/each}
  </ul>
{/if}

<style>
  .head { display: flex; flex-wrap: wrap; gap: 16px 32px; align-items: end; justify-content: space-between; margin-bottom: 20px; }
  h1 { font-family: var(--f-head); font-size: 40px; margin: 0; letter-spacing: .04em; }
  .search {
    display: flex; align-items: center; gap: 8px; padding: 0 12px; min-height: 44px; border: 1px solid var(--line);
    border-radius: 8px; background: var(--panel); min-width: min(360px, 100%);
  }
  .search input { flex: 1; background: none; border: 0; color: inherit; font: inherit; min-height: 40px; outline: none; }
  .cards { list-style: none; padding: 0; margin: 0; display: grid; gap: 12px; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
  .card { padding: 16px; display: grid; gap: 10px; }
  .title { display: grid; text-decoration: none; }
  .title strong { font-family: var(--f-head); font-size: 24px; letter-spacing: .03em; }
  .meta { display: flex; gap: 12px; align-items: center; justify-content: space-between; }
  .chip .icon { font-size: 16px; }
  .error { color: var(--err); }
</style>
