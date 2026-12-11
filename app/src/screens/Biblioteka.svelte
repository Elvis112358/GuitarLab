<script lang="ts">
  import * as api from "../lib/api";
  import type { Nivo, SongState } from "../lib/types";
  import { groupBySource, pollDelay } from "../lib/library/view";
  import { loadNivo, saveNivo } from "../lib/library/nivoi";
  import { sistem } from "../lib/info.svelte";
  import DropZone from "../components/DropZone.svelte";
  import SongCard from "../components/SongCard.svelte";
  import Sistem from "../components/Sistem.svelte";
  import ObjaviPotvrdjene from "../components/ObjaviPotvrdjene.svelte";

  let songs: SongState[] = $state([]);
  let loaded = $state(false);
  let loadError = $state(""); // spisak pjesama nije stigao
  let actionError = $state(""); // zadnja radnja (dodavanje, posao) nije uspjela; osvježavanje spiska je ne briše
  const error = $derived(actionError || loadError);
  let query = $state("");
  let order: "naziv" | "izvodjac" = $state("naziv");
  const groups = $derived(groupBySource(songs, query, order));
  // nivo analize (admin): zapamćen u pregledniku, procjene za tooltip jednom pri učitavanju
  const admin = $derived(sistem.info?.nacin === "admin");
  let nivo: Nivo = $state(loadNivo(localStorage));
  let procjene: Record<Nivo, number | null> = $state({ brza: null, srednja: null, duboka: null, korisnicka: null });
  let procjeneUcitane = false;
  $effect(() => {
    if (!admin || procjeneUcitane) return;
    procjeneUcitane = true;
    api.nivoi().then((d) => { for (const n of d.nivoi) procjene[n.id] = n.procjena_s; }).catch(() => {});
  });
  // „U redu“ na redu „Analizirano za…“: id-evi sklonjenih poslova, samo dok je program otvoren
  let sklonjeni = $state(new Set<string>());
  let zatecen: Set<string> | null = null; // poslovi gotovi već pri prvom učitavanju se ne prikazuju kao novi
  $effect(() => {
    if (zatecen || !loaded) return;
    zatecen = new Set(songs.flatMap((s) => (s.posao && s.posao.state !== "ceka" && s.posao.state !== "radi" ? [s.posao.id] : [])));
    sklonjeni = new Set(zatecen);
  });
  function setNivo(n: Nivo) {
    nivo = n;
    saveNivo(localStorage, n);
  }

  async function refresh() {
    try {
      songs = await api.songs();
      loadError = "";
    } catch (e) {
      loadError = (e as Error).message;
    }
    loaded = true;
  }

  $effect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stop = false;
    const tick = async () => {
      await refresh();
      if (!stop) timer = setTimeout(tick, pollDelay(songs));
    };
    tick();
    return () => { stop = true; clearTimeout(timer); };
  });

  async function act(fn: () => Promise<unknown>) {
    try {
      await fn();
      actionError = "";
    } catch (e) {
      const msg = (actionError = (e as Error).message);
      setTimeout(() => { if (actionError === msg) actionError = ""; }, 10000);
    }
    await refresh();
  }

  const upload = (files: File[]) => act(async () => { for (const f of files) await api.upload(f, admin ? nivo : undefined); });
</script>

<div class="top">
  <div>
    <h1>Biblioteka</h1>
    <p class="muted">Sve tvoje pjesme. Razdvojene trake i akordi ostaju na disku i otvaraju se odmah.</p>
  </div>
  <div class="tools">
    <label class="sr" for="trazi">Traži pjesmu</label>
    <input id="trazi" type="search" placeholder="Traži po nazivu ili izvođaču" bind:value={query} />
    <label class="sort">Redoslijed
      <select bind:value={order}><option value="naziv">Naziv</option><option value="izvodjac">Izvođač</option></select>
    </label>
  </div>
</div>

<Sistem />
<ObjaviPotvrdjene />
<DropZone onfiles={upload} {admin} {nivo} {procjene} onnivo={setNivo} />
{#if error}<p class="error" role="alert">{error}</p>{/if}

{#each groups as g (g.source)}
  <section aria-label={g.name}>
    <h2 class="label">{g.name} <span>{g.songs.length}</span></h2>
    {#each g.songs as s (s.id)}
      <SongCard song={s} {nivo} onjob={(v, n) => act(() => api.startJob(s.id, v, n))} oncancel={(id) => act(() => api.cancelJob(id))} ontekst={() => act(async () => {})}
        sklonjen={!s.posao || sklonjeni.has(s.posao.id)}
        onsakrij={() => { if (s.posao) sklonjeni = new Set([...sklonjeni, s.posao.id]); }} />
    {/each}
  </section>
{:else}
  {#if loaded}<p class="muted">{query ? "Nijedna pjesma ne odgovara pretrazi." : "Nema pjesama. Dodaj prvu iznad."}</p>{/if}
{/each}

<style>
  .top { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 24px; }
  h1 { margin: 0; font-family: var(--f-head); font-weight: 700; font-size: 48px; line-height: 1; }
  .top p { margin: 6px 0 0; }
  .tools { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  input[type="search"], select { min-height: 44px; padding: 0 14px; border-radius: 8px; border: 1px solid var(--line);
    background: var(--panel); color: var(--text); font: inherit; }
  input[type="search"] { width: 280px; max-width: 100%; }
  .sort { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
  section { display: flex; flex-direction: column; gap: 12px; margin-top: 28px; }
  section h2 span { font-weight: 400; margin-left: 6px; }
  .error { color: var(--err); }
</style>
