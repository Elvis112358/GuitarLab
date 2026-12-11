<script lang="ts">
  import { href } from "../lib/router";
  import * as api from "../lib/api";
  import type { Nivo, SongState } from "../lib/types";
  import { activeJob, keyName } from "../lib/library/view";
  import { NIVOI, oko } from "../lib/library/nivoi";
  import JobSteps from "./JobSteps.svelte";
  import { isUser } from "../lib/info.svelte";

  let { song, onjob, oncancel, nivo = "srednja" }: {
    song: SongState; onjob: (vrsta: "razdvajanje" | "analiza", nivo?: Nivo) => void; oncancel: (jobId: string) => void;
    nivo?: Nivo; // zapamćeni nivo iz biblioteke (admin)
  } = $props();
  let menu = $state(false);
  let procjene: Partial<Record<Nivo, number | null>> = $state({});
  let splitEl: HTMLElement | undefined = $state();

  async function openMenu() {
    menu = !menu;
    if (!menu) return;
    try {
      const d = await api.nivoi(song.id);
      procjene = Object.fromEntries(d.nivoi.map((n) => [n.id, n.procjena_s]));
    } catch { procjene = {}; } // bez procjene meni i dalje radi
  }
  function pick(n: Nivo) {
    menu = false;
    onjob("analiza", n); // izbor iz menija ne mijenja zapamćeni nivo
  }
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
    {#if !busy && !song.key}
      {#if isUser()}<button class="btn" type="button" onclick={() => onjob("analiza")}>Analiziraj</button>
      {:else}
        <div class="split" bind:this={splitEl} role="presentation"
          onfocusout={(e) => { if (!splitEl?.contains(e.relatedTarget as Node)) menu = false; }}
          onkeydown={(e) => { if (e.key === "Escape" && menu) { e.stopPropagation(); menu = false; } }}>
          <button class="btn main" type="button" onclick={() => onjob("analiza", nivo)}>
            Analiziraj <span class="muted">{NIVOI.find((n) => n.id === nivo)?.naziv}</span>
          </button>
          <button class="btn arrow" type="button" aria-label="Drugi nivo analize" aria-haspopup="true" aria-expanded={menu}
            onclick={openMenu}><span class="icon" aria-hidden="true">expand_more</span></button>
          {#if menu}
            <menu aria-label="Nivo analize">
              {#each NIVOI as n (n.id)}
                <li><button type="button" onclick={() => pick(n.id)}>
                  <span>{n.naziv}</span><span class="muted">{procjene[n.id] != null ? `oko ${oko(procjene[n.id] ?? null)}` : ""}</span>
                </button></li>
              {/each}
            </menu>
          {/if}
        </div>
      {/if}
    {/if}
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
  .split { position: relative; display: inline-flex; }
  .split .main { border-radius: 8px 0 0 8px; gap: 6px; }
  .split .arrow { border-radius: 0 8px 8px 0; border-left: 0; width: 40px; padding: 0; justify-content: center; }
  .split .arrow .icon { font-size: 20px; }
  menu { position: absolute; z-index: 30; top: calc(100% + 6px); right: 0; min-width: 220px; margin: 0; padding: 4px; list-style: none;
    border: 1px solid var(--line); border-radius: 8px; background: var(--panel); box-shadow: 0 10px 28px rgba(0, 0, 0, .45); }
  menu button { display: flex; width: 100%; min-height: 44px; align-items: center; justify-content: space-between; gap: 16px; padding: 0 12px;
    border: 0; border-radius: 6px; background: transparent; color: var(--text); font: 500 15px var(--f-body); cursor: pointer; }
  menu button:hover, menu button:focus-visible { background: var(--bg); }
</style>
