<script lang="ts">
  // Moje verzije (vlasnik) i verzije gdje sam kolaborator ili pozvan.
  import { message, server } from "../state.svelte";
  import type { Verzija } from "../types";

  let list = $state<Verzija[] | null>(null);
  let error = $state("");

  $effect(() => {
    server.call<{ verzije: Verzija[] }>("GET", "/api/my/versions")
      .then((r) => (list = r.verzije)).catch((e) => (error = message(e)));
  });

  const own = $derived((list ?? []).filter((v) => v.uloga === "vlasnik"));
  const others = $derived((list ?? []).filter((v) => v.uloga !== "vlasnik"));
  const ROLE: Record<string, string> = { kolaborator: "kolaborator", pozvan: "poziv čeka odgovor" };
</script>

<h1>Moje verzije</h1>
{#if error}
  <p class="error" role="alert">{error}</p>
{:else if list === null}
  <p class="muted" role="status">Učitavam…</p>
{:else}
  <section>
    <h2 class="label">Moje ({own.length})</h2>
    {#if !own.length}
      <p class="muted">Još nemaš objavljenih verzija. Verziju objavljuješ iz programa na računaru (dugme Objavi u playeru).</p>
    {/if}
    <ul class="list">
      {#each own as v (v.id)}
        <li class="panel">
          <a href="#/verzija/{v.id}"><strong>{v.song.naziv}</strong> <span class="muted">{v.song.izvodjac}</span></a>
          <span class="muted">{v.javno ? "javno" : "privatno"}{v.tekst_javno ? "" : " · bez teksta"} · revizija {v.revizija} · glasova: {v.glasova}</span>
        </li>
      {/each}
    </ul>
  </section>
  <section>
    <h2 class="label">Kao kolaborator ({others.length})</h2>
    {#if !others.length}<p class="muted">Niko te još nije pozvao kao kolaboratora.</p>{/if}
    <ul class="list">
      {#each others as v (v.id)}
        <li class="panel">
          <a href="#/verzija/{v.id}"><strong>{v.song.naziv}</strong> <span class="muted">{v.song.izvodjac}</span></a>
          <span class="muted">{v.vlasnik?.ime ?? "?"} · {ROLE[v.uloga ?? ""] ?? ""}</span>
        </li>
      {/each}
    </ul>
  </section>
{/if}

<style>
  h1 { font-family: var(--f-head); font-size: 40px; margin: 0 0 16px; letter-spacing: .04em; }
  section { margin-bottom: 24px; }
  .list { list-style: none; padding: 0; display: grid; gap: 8px; max-width: 820px; }
  li { padding: 12px 16px; display: flex; flex-wrap: wrap; gap: 4px 16px; justify-content: space-between; align-items: center; }
  li a { text-decoration: none; }
  li strong { font-family: var(--f-head); font-size: 22px; letter-spacing: .03em; }
  .error { color: var(--err); }
</style>
