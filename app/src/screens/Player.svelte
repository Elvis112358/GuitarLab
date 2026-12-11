<script lang="ts">
  import { onDestroy, untrack } from "svelte";
  import { keyAction } from "../lib/player/keys";
  import * as api from "../lib/api";
  import type { PlayerData } from "../lib/types";
  import { href } from "../lib/router";
  import { keyName } from "../lib/library/view";
  import { nivoPosla } from "../lib/library/nivoi";
  import { Transport } from "../lib/audio/transport";
  import { fitMix, gains, isGuitar, load as loadMix, save as saveMix, TRACKS, type MixState, type Track } from "../lib/audio/mixer";
  import { nowAndNext, playable } from "../lib/player/chords";
  import { secs } from "../lib/player/format";
  import TransportBar from "../components/Transport.svelte";
  import ChordCard from "../components/ChordCard.svelte";
  import Mixer from "../components/Mixer.svelte";
  import LyricsWindow from "../components/LyricsWindow.svelte";
  import SongFlow from "../components/SongFlow.svelte";
  import { isUser, sistem } from "../lib/info.svelte";
  import Objavi from "../components/Objavi.svelte";
  import Fretboard from "../components/Fretboard.svelte";
  import LayerSwitch from "../components/LayerSwitch.svelte";
  import Tab from "../components/Tab.svelte";
  import Fokus from "../components/Fokus.svelte";
  import AnalizaIzbor from "../components/AnalizaIzbor.svelte";
  import DodajTekst from "../components/DodajTekst.svelte";
  import { lokativ, mozeUrediti, porukaPreuzeto } from "../lib/player/analize";
  import type { Nivo } from "../lib/types";
  import { downbeatPhase } from "../lib/player/beats";
  import { neckFrets, noteWindow } from "../lib/player/neck";
  import { STARA, guitarTracks, layerDef, layerEmpty, layerNotes, layerThreshold, namedLayers, pickSource, usableSources } from "../lib/player/layers";
  import { loadSource, loadView, saveSource, saveView } from "../lib/player/view";

  let { id, t }: { id: string; t?: number } = $props();

  let data = $state<PlayerData | null>(null);
  let error = $state("");
  let loading = $state("");
  let notice = $state("");
  let tekstOpen = $state(false); // prozor „Dodaj tekst“
  let zauzeta = $state(false); // posao na pjesmi čeka ili radi: aktivna analiza se ne mijenja
  let ready = $state(false);
  let playing = $state(false);
  let time = $state(0);
  let duration = $state(0);
  let rate: 0.5 | 0.75 | 1 = $state(1);
  let loopA = $state<number | null>(null);
  let loopB = $state<number | null>(null);
  let allTracks: Track[] = $state([]); // sve učitane trake, i gitare svih izvora
  let mix = $state<MixState | null>(null);
  // izvor gitara (admin: Stereo / Note); mikser prikazuje samo gitarske trake izabranog izvora
  let savedSource = $state<string | null>(null);
  const sources = $derived(data ? usableSources(data, allTracks) : []);
  const izvor = $derived(data ? pickSource(data, savedSource, sources) : null);
  const tracks = $derived.by(() => {
    const g = data ? guitarTracks(data, izvor) : ["guitar"];
    const shown = allTracks.filter((t) => !isGuitar(t) || g.includes(t));
    // nijedna gitara izvora nije učitana (npr. stara analiza bez traka): cijela gitara ostaje u mikseru
    return shown.some(isGuitar) || !allTracks.includes("guitar") ? shown : allTracks.filter((t) => !isGuitar(t) || t === "guitar");
  });
  const guitarNames = $derived.by(() => {
    const out: Record<string, string> = {}, colors: Record<string, string> = {};
    const src = data?.gitare && izvor ? data.gitare.izvori[izvor] : null;
    if (src && new Set(src.slojevi.map((l) => l.traka)).size > 1)
      for (const l of src.slojevi) { out[l.traka] = l.naziv; colors[l.traka] = layerDef(l.id).boja ?? "var(--accent)"; }
    return { names: out, colors };
  });
  $effect(() => { if (mix && tracks.length) tr.setGains(gains(mix, tracks, allTracks)); });
  const SOURCE_NAMES: Record<string, string> = { stereo: "Stereo", note: "Note" };

  const tr = new Transport();
  tr.onend = () => { playing = false; time = tr.time(); };
  let raf = 0;
  const tick = () => {
    time = tr.time();
    if (tr.playing) raf = requestAnimationFrame(tick);
  };

  const chords = $derived(data ? playable(data.chords) : []);
  const nn = $derived(nowAndNext(chords, time, 3));
  const flagged = $derived(data ? data.chords.filter((c) => c.flag).length : 0);

  let view = $state(loadView());
  $effect(() => saveView(view));
  let gpTrack = $state(0); // admin sloj GP (referenca): koja GP traka
  const notes = $derived(data ? layerNotes(view.layer, data, gpTrack, izvor) : []);
  const win = $derived(noteWindow(notes, time));
  const dimBelow = $derived(data ? layerThreshold(view.layer, data) : 0);
  // isti broj pragova za sve slojeve pjesme, da se vrat ne mijenja pri prebacivanju
  const frets = $derived(data ? neckFrets([data.notes, data.lead ?? [], data.ritam ?? [], data.bass, ...(data.gp ?? []).map((t) => t.notes),
    ...Object.values(data.gitare?.izvori ?? {}).flatMap((s) => s.slojevi.map((l) => l.notes))]) : 15);
  const empty = $derived(data ? layerEmpty(view.layer, data, gpTrack, izvor) : null);
  let focus = $state(false);
  const phase = $derived(data ? downbeatPhase(data.beats, chords.map((c) => c.s)) : 0);
  function stop() {
    if (tr.playing) tr.pause();
    playing = false;
    time = tr.time();
    if (!focus) return;
    focus = false;
    // fokus tipkovnice nazad na dugme Fokus, da korisnik ne izgubi mjesto
    setTimeout(() => document.querySelector<HTMLButtonElement>("[data-fokus]")?.focus());
  }

  async function open(songId: string) {
    error = ""; ready = false;
    try {
      const d = await api.player(songId);
      data = d;
      api.jobs().then((js) => { zauzeta = js.some((j) => j.song_id === songId && (j.state === "ceka" || j.state === "radi")); })
        .catch(() => { zauzeta = false; });
      savedSource = loadSource(songId);
      const stems = d.stems.filter((s): s is { name: Track; url: string } => (TRACKS as readonly string[]).includes(s.name));
      const urls: Record<string, string> = stems.length ? Object.fromEntries(stems.map((s) => [s.name, s.url])) : { audio: d.audio };
      loading = stems.length ? `Učitavam trake 0/${stems.length}` : "Učitavam pjesmu";
      await tr.load(urls, (done, total) => { if (stems.length) loading = `Učitavam trake ${done}/${total}`; });
      allTracks = stems.map((s) => s.name);
      if (allTracks.length) mix = fitMix(loadMix(songId, allTracks), tracks); // jačine primjenjuje $effect iznad
      duration = tr.duration;
      ready = true;
      const at = untrack(() => t); // „Nazad u player“ iz editora: isto mjesto, bez puštanja
      if (at !== undefined) seek(Math.min(at, duration));
    } catch (e) {
      error = e instanceof api.ApiError ? e.message : `Pjesma se ne može učitati: ${(e as Error).message}`;
    } finally {
      loading = "";
    }
  }
  $effect(() => { open(id); });
  // Izbor aktivne analize (admin): server vrati kopiju, pa se player učita iznova na istom mjestu u pjesmi
  async function setAktivna(n: Nivo) {
    const at = tr.time();
    if (tr.playing) { tr.pause(); playing = false; }
    try {
      await api.setAktivna(id, n);
      await open(id);
      if (ready) seek(Math.min(at, duration));
    } catch (e) {
      notice = (e as Error).message;
    }
  }
  // „U redu“ na poruci o vraćenim vremenima riječi: skloni odmah; ako server ne uspije, poruka se vrati pri sljedećem otvaranju
  function closeNotice() {
    if (!data) return;
    data.words_notice = null;
    api.closeWordsNotice(data.id).catch((e) => console.warn("Poruka o vremenima riječi nije zatvorena:", e));
  }
  // „Ispravi ovdje“: editor u pogledu Uz pjesmu na istom mjestu u pjesmi
  function fixHere() {
    if (!data) return;
    if (tr.playing) { tr.pause(); playing = false; }
    location.hash = href({ name: "editor", id: data.id, t: tr.time(), pogled: "uz" });
  }
  onDestroy(() => { cancelAnimationFrame(raf); tr.dispose(); tr.ctx.close(); });

  async function toggle() {
    if (!ready) return;
    if (tr.playing) { tr.pause(); playing = false; time = tr.time(); return; }
    await tr.play();
    playing = true;
    raf = requestAnimationFrame(tick);
  }
  function seek(t: number) {
    tr.seek(t);
    time = tr.time();
  }
  function setRate(r: 0.5 | 0.75 | 1) { rate = r; tr.setRate(r); }
  function loop() {
    if (loopA === null) loopA = tr.time();
    else if (loopB === null) {
      const t = tr.time();
      if (t <= loopA) { loopA = t; return; }
      loopB = t;
    } else { loopA = null; loopB = null; }
    tr.setLoop(loopB === null ? null : loopA, loopB);
    time = tr.time();
  }
  const STARTED: Record<string, string> = {
    razdvajanje: "Razdvajanje traka je pokrenuto.", analiza: "Analiza je pokrenuta.",
    vokali: "Izdvajanje glavnog i pratećeg vokala je pokrenuto.", klavir: "Izdvajanje klavira (SW) je pokrenuto.",
    gitare: "Note gitara se računaju.", becruily: "Gitara se ponovo izdvaja s becruilyjem.",
  };
  async function job(vrsta: "razdvajanje" | "analiza" | "vokali" | "klavir" | "gitare" | "becruily") {
    try {
      await api.startJob(id, vrsta, nivoPosla(vrsta, sistem.info?.nacin === "admin", localStorage));
      notice = `${STARTED[vrsta]} Napredak se vidi u biblioteci.`;
    } catch (e) {
      notice = (e as Error).message;
    }
  }
  function onkey(e: KeyboardEvent) {
    const el = e.target instanceof Element ? e.target : null;
    const act = keyAction(e, {
      inInput: !!el?.closest("input, select, textarea, [contenteditable]"),
      onButton: !!el?.closest("button:not([data-lyric-row])"), // stih u prozoru teksta: razmaknica je pauza, ne skok
      onPause: !!el?.closest("[data-pauza]"),
    }, focus);
    if (!act) return;
    e.preventDefault(); // i dugme sa fokusom tada ne klikne
    if (act === "stop") stop();
    else toggle();
  }
</script>

<svelte:window onkeydown={onkey} />

{#if data?.dodaci?.tekst}
  <DodajTekst id={data.id} open={tekstOpen} onclose={() => (tekstOpen = false)}
    onstarted={() => { tekstOpen = false; zauzeta = true; notice = "Tekst se poravnava s vokalom. Napredak se vidi u biblioteci."; }} />
{/if}

{#if error}
  <p class="error" role="alert">{error}</p>
  <a class="btn" href="#/">Nazad u biblioteku</a>
{:else if data}
  <div class="player">
    <header>
      <div class="title">
        <h1>{data.title}</h1>
        <p class="muted">{data.artist || "Nepoznat izvođač"}</p>
      </div>
      <dl>
        <div><dt>Tonalitet</dt><dd>{keyName(data.key)}</dd></div>
        <div><dt>Tempo</dt><dd>{data.tempo ? `${data.tempo} BPM` : "–"}</dd></div>
        <div><dt>Štimanje</dt><dd>EADGBE</dd></div>
        {#if data.analize?.length}
          <AnalizaIzbor analize={data.analize} aktivna={data.aktivna ?? null} disabled={zauzeta} onchange={setAktivna} />
        {/if}
      </dl>
      {#if data.akordi !== "nema" && !isUser()}
        {#if mozeUrediti(data.aktivna ?? null, data.osnova ?? null)}<a class="btn" href={href({ name: "editor", id: data.id })}>Uredi akorde i tekst</a>
        {:else}<span class="lock"><span class="icon" aria-hidden="true">lock</span>Akordi se uređuju na {lokativ(data.osnova as Nivo)}</span>{/if}
      {/if}
      {#if data.chords.length}<Objavi id={data.id} />{/if}
    </header>

    <TransportBar {playing} {time} {duration} {rate} {loopA} {loopB} disabled={!ready}
      ontoggle={toggle} onseek={seek} onrate={setRate} onloop={loop} onfocus={() => (focus = true)} />
    {#if data.aktivna && porukaPreuzeto(data.aktivna, data.preuzeto ?? [])}
      <p class="preuzeto muted">{porukaPreuzeto(data.aktivna, data.preuzeto ?? [])}</p>
    {/if}
    {#if loading}<p class="muted" role="status">{loading}…</p>{/if}
    {#if notice}<p role="status">{notice}</p>{/if}

    <div class="mid">
      {#if chords.length}
        <section aria-label="Akordi" class="chords">
          {#if nn.now}<ChordCard chord={nn.now} big when="još {secs(nn.left)}" />
          {:else}<div class="card-empty"><p class="muted">Sada</p><p class="dash">–</p></div>{/if}
          <div class="next">
            {#each nn.next as n, i}
              <ChordCard chord={n.chord} when="za {secs(n.in)}" dim={[1, 0.8, 0.65][i]} />
            {/each}
          </div>
        </section>
      {:else}
        <section class="empty panel">
          <p>Pjesma još nema akorde.</p>
          <button class="btn pri" type="button" onclick={() => job("analiza")}>Analiziraj</button>
        </section>
      {/if}
      {#if tracks.length && mix}
        <div class="trake">
          <Mixer id={data.id} {tracks} bind:mix onchange={(g) => tr.setGains(g)} names={guitarNames.names} colors={guitarNames.colors} />
          {#if data.dodaci?.vokali || data.dodaci?.klavir || data.dodaci?.gitare || data.dodaci?.becruily || data.dodaci?.tekst}
            <div class="dodaci" aria-label="Dodatne trake">
              {#if data.dodaci.tekst && !zauzeta}<button class="btn" type="button" onclick={() => (tekstOpen = true)}
                title="Zalijepi tekst: program nađe kad se pjeva svaka riječ i stavi akorde iznad riječi"><span class="icon" aria-hidden="true">lyrics</span>Dodaj tekst</button>{/if}
              {#if data.dodaci.vokali}<button class="btn" type="button" onclick={() => job("vokali")} title="Karaoke model, traje oko 7× dužine pjesme">Dodaj glavni i prateći vokal</button>{/if}
              {#if data.dodaci.klavir}<button class="btn" type="button" onclick={() => job("klavir")} title="BS-RoFormer SW, traje oko 8× dužine pjesme">Izdvoji klavir (SW)</button>{/if}
              {#if data.dodaci.gitare}<button class="btn" type="button" onclick={() => job("gitare")} title="basic-pitch na gitarskoj traci, nekoliko minuta">Dodaj note gitara</button>{/if}
              {#if data.dodaci.becruily}<button class="btn" type="button" onclick={() => job("becruily")} title="Gitara je glavni instrument: becruily je daje čistije od Demucsa, traje oko 6× dužine pjesme">Izdvoji gitaru (becruily)</button>{/if}
            </div>
          {/if}
        </div>
      {:else if ready}
        <section class="empty panel" aria-label="Trake">
          <h2 class="label">Trake</h2>
          <p class="muted">Trake nisu razdvojene, pa svira cijela pjesma.</p>
          <button class="btn" type="button" onclick={() => job("razdvajanje")}>Razdvoji trake</button>
        </section>
      {/if}
    </div>

    {#if flagged}
      <p class="flagnote"><span class="q" aria-hidden="true">?</span>Nesiguran akord: analiza nije sigurna, poslušaj i provjeri. U pjesmi ih je {flagged}.
        <a href={href({ name: "editor", id: data.id })}>Provjeri ih u editoru</a></p>
    {/if}

    {#if data.lines?.length}<LyricsWindow {data} {time} mode={view.hidden ? "bez_vrata" : "vrat"} onseek={seek}
      notice={data.words_notice ?? null} onnoticeclose={closeNotice}
      onfix={data.akordi !== "nema" && !isUser() ? fixHere : undefined} />{/if}

    <section class="neck" aria-label="Vrat gitare">
      <div class="neckbar">
        <h2 class="label">Vrat gitare</h2>
        <LayerSwitch layer={view.layer} onchange={(l) => (view = { ...view, layer: l })} layers={namedLayers(data, izvor)} />
        {#if sources.length > 1}
          <select class="gp-track" aria-label="Izvor gitara" value={izvor}
            onchange={(e) => { savedSource = e.currentTarget.value; saveSource(data!.id, savedSource);
              if (mix) { mix = fitMix(mix, tracks); saveMix(data!.id, mix); } }}>
            {#each sources as s}<option value={s}>{SOURCE_NAMES[s] ?? s}</option>{/each}
          </select>
        {/if}
        {#if view.layer === "gp" && data.gp?.length}
          <select class="gp-track" aria-label="GP traka" bind:value={gpTrack}>
            {#each data.gp as t, i}<option value={i}>{t.naziv} ({t.uloga})</option>{/each}
          </select>
        {/if}
        <button class="btn" type="button" aria-expanded={!view.hidden} onclick={() => (view = { ...view, hidden: !view.hidden })}>
          <span class="icon" aria-hidden="true">{view.hidden ? "visibility" : "visibility_off"}</span>{view.hidden ? "Prikaži vrat" : "Sakrij vrat"}
        </button>
      </div>
      {#if data.stara_gitara}<p class="muted">{STARA}</p>{/if}
      {#if !view.hidden}
        {#if empty}
          <div class="empty-layer">
            <p class="muted">{empty}</p>
            {#if !data.analiza}<button class="btn" type="button" onclick={() => job("analiza")}>Analiziraj</button>{/if}
          </div>
        {:else}
          <Fretboard layer={view.layer} chord={nn.now?.c ?? null} {win} frets={frets} {dimBelow} />
        {/if}
      {/if}
    </section>
    {#if !empty}<Tab layer={view.layer} {chords} {notes} beats={data.beats} {time} onseek={seek} {dimBelow} />{/if}
    <SongFlow sections={data.sections} {time} onseek={seek} />
  </div>
  {#if focus}
    <Fokus {data} {chords} layer={view.layer} onlayer={(l) => (view = { ...view, layer: l })} {time} {duration} {playing} {rate}
      {loopA} {loopB} {phase} ontoggle={toggle} onstop={stop} onseek={seek} {gpTrack} {izvor} />
  {/if}
{:else}
  <p class="muted" role="status">Učitavam pjesmu…</p>
{/if}

<style>
  .player { display: flex; flex-direction: column; gap: 18px; }
  .trake { flex: 1 1 320px; min-width: 0; display: flex; flex-direction: column; gap: 8px; }
  .trake :global(.mixer) { flex: 0 0 auto; }
  .dodaci { display: flex; flex-wrap: wrap; gap: 8px; }
  header { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 28px; }
  .title { flex: 1 1 360px; min-width: 0; }
  h1 { margin: 0; font-family: var(--f-head); font-weight: 700; font-size: 30px; line-height: 1.1; }
  .title p { margin: 2px 0 0; font-size: 14px; }
  dl { display: flex; gap: 24px; margin: 0; }
  dt { font-size: 13px; color: var(--muted); }
  dd { margin: 0; font-weight: 600; font-size: 17px; }
  .btn { min-height: 44px; }
  .lock { min-height: 44px; padding: 0 14px; border-radius: 8px; border: 1px dashed var(--line); display: inline-flex;
    align-items: center; gap: 8px; color: var(--muted); font-size: 15px; }
  .lock .icon { font-size: 20px; }
  .preuzeto { margin: -8px 0 0; font-size: 14px; }
  .mid { display: flex; flex-wrap: wrap; gap: 18px; align-items: stretch; }
  .chords { flex: 999 1 640px; min-width: 0; display: flex; gap: 14px; align-items: flex-end; }
  .next { flex: 1 1 0; min-width: 0; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
  .card-empty { flex: none; width: 200px; padding: 14px 18px; border-radius: 10px; border: 2px solid var(--line); }
  .card-empty p { margin: 0; }
  .dash { font-family: var(--f-head); font-size: 64px; line-height: 1; color: var(--muted); }
  .empty { flex: 1 1 300px; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; align-items: flex-start; }
  .empty p { margin: 0; }
  .flagnote { margin: -4px 0 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; font-size: 14px; color: var(--muted); }
  .flagnote a { color: var(--text); }
  .q { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 50%; border: 1.5px dashed var(--text); color: var(--text); font-weight: 700; font-size: 13px; }
  .error { color: var(--err); }
  .neck { display: flex; flex-direction: column; gap: 12px; padding: 14px 18px; border-radius: 10px; background: var(--panel); }
  .neckbar { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; }
  .neckbar .label { margin-right: auto; }
  .neckbar .btn { display: inline-flex; align-items: center; gap: 8px; }
  .gp-track { min-height: 40px; padding: 0 10px; border: 1px solid var(--line); border-radius: 8px;
    background: var(--panel); color: var(--text); font: 500 14px var(--f-body); }
  .empty-layer { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
  .empty-layer p { margin: 0; }
</style>
