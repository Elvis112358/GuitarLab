<script lang="ts">
  // Sve verzije jedne pjesme, po glasovima (svaka ima svog vlasnika).
  import { message, server } from "../state.svelte";
  import type { Verzija } from "../types";

  let { id }: { id: number } = $props();
  let data = $state<{ pjesma: { naziv: string; izvodjac: string }; verzije: Verzija[] } | null>(null);
  let error = $state("");

  $effect(() => {
    server.call<typeof data>("GET", `/api/songs/${id}`).then((d) => (data = d)).catch((e) => (error = message(e)));
  });
</script>

{#if error}
  <p class="error" role="alert">{error}</p>
{:else if !data}
  <p class="muted" role="status">Učitavam…</p>
{:else}
  <h1>{data.pjesma.naziv}</h1>
  <p class="muted">{data.pjesma.izvodjac} · {data.verzije.length} {data.verzije.length === 1 ? "verzija" : "verzije"}</p>
  <ul class="list">
    {#each data.verzije as v, i (v.id)}
      <li class="panel">
        <a href="#/verzija/{v.id}">
          <strong>{i === 0 ? "Najbolje ocijenjena" : `Verzija ${i + 1}`}</strong>
          <span class="muted">{v.vlasnik?.ime ?? "?"} · {v.tonalitet ?? "–"}{v.bpm ? ` · ${Math.round(v.bpm)} BPM` : ""} · revizija {v.revizija}</span>
        </a>
        <span class="chip"><span class="icon" aria-hidden="true">thumb_up</span>{v.glasova}</span>
      </li>
    {/each}
  </ul>
{/if}

<style>
  h1 { font-family: var(--f-head); font-size: 40px; margin: 0; letter-spacing: .04em; }
  .list { list-style: none; padding: 0; display: grid; gap: 10px; max-width: 720px; }
  li { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 14px 16px; }
  li a { display: grid; text-decoration: none; }
  .chip .icon { font-size: 16px; }
  .error { color: var(--err); }
</style>
