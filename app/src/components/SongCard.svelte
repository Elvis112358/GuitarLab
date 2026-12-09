<script lang="ts">
  import { href } from "../lib/router";
  import type { SongState } from "../lib/types";
  import { activeJob, keyName } from "../lib/library/view";
  import JobSteps from "./JobSteps.svelte";
  import { isUser } from "../lib/info.svelte";

  let { song, onjob, oncancel }: {
    song: SongState; onjob: (vrsta: "razdvajanje" | "analiza") => void; oncancel: (jobId: string) => void;
  } = $props();
  const busy = $derived(activeJob(song));
  const stemsLabel = $derived(["Trake",
    song.guitar_share !== null ? `gitara ${Math.round(song.guitar_share * 100)} %` : "",
    song.guitar_model ?? ""].filter(Boolean).join(" · "));
  const showJob = $derived(!!song.posao && (busy || song.posao.state === "greska"));
</script>

<article class:busy>
  <div class="head">
    <h2>{song.title}</h2>
    <p class="muted">{song.artist || "Nepoznat izvođač"}</p>
  </div>
  <dl>
    <div><dt>Tonalitet</dt><dd>{keyName(song.key)}</dd></div>
    <div><dt>Tempo</dt><dd>{song.tempo ? `${song.tempo} BPM` : "–"}</dd></div>
    <div><dt>Akordi</dt><dd>{song.chords.length ? song.chords.join(", ") : "–"}</dd></div>
  </dl>
  <div class="chips">
    {#if isUser()}<!-- korisnička verzija: akordi su iz analize, bez akordi.txt i potvrde -->
    {:else if song.akordi === "potvrdjeno"}<span class="chip ok"><span class="icon">check</span>Akordi potvrđeni</span>
    {:else if song.akordi === "nacrt"}<span class="chip">Akordi: nacrt</span>
    {:else}<span class="chip muted">Bez akordi.txt</span>{/if}
    {#if song.trake === "gotove"}
      <span class="chip">{stemsLabel}</span>
    {:else}<span class="chip muted">Trake nisu razdvojene</span>{/if}
  </div>
  <div class="actions">
    <a class="btn pri" href={href({ name: "player", id: song.id })}>Vježbaj</a>
    {#if song.akordi !== "nema" && !isUser()}<a class="btn" href={href({ name: "editor", id: song.id })}>Uredi akorde</a>
    {:else if !isUser()}<a class="btn" href={href({ name: "editor", id: song.id })}>Zalijepi tekst</a>{/if}
    {#if !busy && song.trake === "nema"}<button class="btn" type="button" onclick={() => onjob("razdvajanje")}>Razdvoji trake</button>{/if}
    {#if !busy && !song.key}<button class="btn" type="button" onclick={() => onjob("analiza")}>Analiziraj</button>{/if}
  </div>
  {#if showJob && song.posao}
    <JobSteps job={song.posao} oncancel={() => oncancel(song.posao!.id)} />
  {/if}
</article>

<style>
  article { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 28px; padding: 18px 20px; border-radius: 12px; background: var(--panel); }
  article.busy { background: transparent; border: 1px solid var(--line); }
  .head { flex: 1 1 280px; min-width: 0; }
  h2 { margin: 0; font-family: var(--f-head); font-weight: 700; font-size: 26px; line-height: 1.1; }
  .head p { margin: 2px 0 0; font-size: 14px; }
  dl { display: grid; grid-template-columns: 90px 90px minmax(160px, 300px); gap: 20px; margin: 0; }
  dt { font-size: 13px; color: var(--muted); }
  dd { margin: 0; font-weight: 600; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; flex: 1 1 100%; }
  .chip.ok { border-color: var(--ok); color: var(--ok); }
  .chip .icon { font-size: 16px; }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }
  .actions .btn.pri { background: var(--text); border-color: var(--text); }
</style>
