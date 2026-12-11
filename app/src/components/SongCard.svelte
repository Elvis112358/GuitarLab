<script lang="ts">
  import { href } from "../lib/router";
  import * as api from "../lib/api";
  import type { Nivo, SongState } from "../lib/types";
  import { activeJob, gotovoRed, keyName } from "../lib/library/view";
  import { NIVOI, oko } from "../lib/library/nivoi";
  import JobSteps from "./JobSteps.svelte";
  import DodajTekst from "./DodajTekst.svelte";
  import { isUser } from "../lib/info.svelte";

  type Vrsta = "razdvajanje" | "analiza" | "vokali" | "klavir" | "gitare" | "becruily";
  let { song, onjob, oncancel, nivo = "srednja", sklonjen = true, onsakrij = () => {}, ontekst = () => {} }: {
    song: SongState; onjob: (vrsta: Vrsta, nivo?: Nivo) => void; oncancel: (jobId: string) => void;
    ontekst?: () => void; // „Dodaj tekst“ pokrenuo posao: biblioteka osvježi kartice
    nivo?: Nivo; // zapamćeni nivo iz biblioteke (admin)
    sklonjen?: boolean; onsakrij?: () => void; // red „Analizirano za…“ je sklonjen („U redu“), samo u memoriji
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
  let tekstOpen = $state(false);
  const stemsLabel = $derived(["Trake",
    song.guitar_share !== null ? `gitara ${Math.round(song.guitar_share * 100)} %` : "",
    song.guitar_model ?? ""].filter(Boolean).join(" · "));
  const showJob = $derived(!!song.posao && (busy || song.posao.state === "greska"));
  const done = $derived(song.posao?.state === "gotovo" && song.posao.kind === "analiza" && !sklonjen && !isUser() ? song.posao : null);
  const doneInfo = $derived([song.key ? keyName(song.key) : "", song.tempo ? `${song.tempo} BPM` : ""].filter(Boolean).join(", "));
  function retry() {
    const j = song.posao!;
    onjob(j.kind as Vrsta, j.kind === "analiza" ? j.nivo ?? undefined : undefined);
  }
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
    {:else if !isUser()}<button class="btn" type="button" disabled={busy} onclick={() => (tekstOpen = true)}>
      <span class="icon" aria-hidden="true">lyrics</span>Dodaj tekst</button>{/if}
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
    <JobSteps job={song.posao} oncancel={() => oncancel(song.posao!.id)}
      onretry={["razdvajanje", "analiza", "vokali", "klavir", "gitare", "becruily"].includes(song.posao.kind) ? retry : undefined} />
  {:else if done}
    <div class="done">
      <p><span class="icon ok" aria-hidden="true">check_circle</span>{gotovoRed(done)}{doneInfo ? ` ${doneInfo}.` : ""}</p>
      <div class="dodaci">
        {#if song.dodaci?.vokali}<button class="btn" type="button" onclick={() => onjob("vokali")}><span class="icon" aria-hidden="true">add</span>Glavni vokal</button>{/if}
        {#if song.dodaci?.klavir}<button class="btn" type="button" onclick={() => onjob("klavir")}><span class="icon" aria-hidden="true">add</span>Klavir (SW)</button>{/if}
        {#if song.dodaci?.gitare}<button class="btn" type="button" onclick={() => onjob("gitare")}><span class="icon" aria-hidden="true">add</span>Note gitara</button>{/if}
        {#if song.dodaci?.becruily}<button class="btn" type="button" onclick={() => onjob("becruily")} title="Gitara je glavni instrument: becruily je daje čistije od Demucsa"><span class="icon" aria-hidden="true">add</span>Becruily gitara</button>{/if}
        <button class="btn ghost" type="button" onclick={onsakrij}>U redu</button>
      </div>
    </div>
  {/if}
</article>
{#if song.akordi === "nema" && !isUser()}
  <DodajTekst id={song.id} open={tekstOpen} onclose={() => (tekstOpen = false)} onstarted={() => { tekstOpen = false; ontekst(); }} />
{/if}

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
  .done { flex: 1 1 100%; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px;
    padding-top: 14px; border-top: 1px solid var(--line); }
  .done p { margin: 0; display: flex; align-items: center; gap: 8px; }
  .done .icon.ok { font-size: 20px; color: var(--accent); }
  .dodaci { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .dodaci .btn { gap: 6px; }
  .dodaci .btn .icon { font-size: 18px; }
  .btn.ghost { border-color: transparent; color: var(--muted); }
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
