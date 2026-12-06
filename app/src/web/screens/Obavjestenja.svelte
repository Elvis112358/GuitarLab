<script lang="ts">
  // Obavještenja (zadnjih 100); otvaranje stranice ih označi pročitanim.
  import { notifView } from "../obavjestenja";
  import { message, server, session } from "../state.svelte";
  import type { Obavjestenje } from "../types";

  let list = $state<Obavjestenje[] | null>(null);
  let error = $state("");

  $effect(() => {
    server.call<{ obavjestenja: Obavjestenje[] }>("GET", "/api/notifications")
      .then(async (r) => {
        list = r.obavjestenja;
        const ids = r.obavjestenja.filter((n) => !n.procitano).map((n) => n.id);
        if (ids.length) {
          await server.call("POST", "/api/notifications/procitano", { ids });
          session.unread = 0;
        }
      })
      .catch((e) => (error = message(e)));
  });

  const when = (iso: string) => new Date(iso).toLocaleString("bs-BA", { dateStyle: "medium", timeStyle: "short" });
</script>

<h1>Obavještenja</h1>
{#if error}
  <p class="error" role="alert">{error}</p>
{:else if list === null}
  <p class="muted" role="status">Učitavam…</p>
{:else if !list.length}
  <p class="muted">Nema obavještenja.</p>
{:else}
  <ul class="list">
    {#each list as n (n.id)}
      {@const view = notifView(n)}
      <li class="panel" class:new={!n.procitano}>
        {#if view.link}<a href={view.link}>{view.tekst}</a>{:else}<span>{view.tekst}</span>{/if}
        <span class="muted small">{when(n.vrijeme)}</span>
      </li>
    {/each}
  </ul>
{/if}

<style>
  h1 { font-family: var(--f-head); font-size: 40px; margin: 0 0 16px; letter-spacing: .04em; }
  .list { list-style: none; padding: 0; display: grid; gap: 8px; max-width: 720px; }
  li { padding: 12px 16px; display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
  li.new { border-left: 3px solid var(--accent); }
  .small { font-size: 13px; }
  .error { color: var(--err); }
</style>
