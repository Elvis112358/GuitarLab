<script lang="ts">
  // Editor akorada (Uređivanje): pogledi Uz pjesmu (tekst kao u playeru, klik ispravlja), Tekst (akordi.txt) i
  // Precizno (traka iz starog pregleda akorada, sva ista ponašanja).
  import { onDestroy, tick as settle, untrack } from "svelte";
  import * as api from "../lib/api";
  import { guard, href } from "../lib/router";
  import { Transport } from "../lib/audio/transport";
  import { applyMessage, ReviewStore, type Summary } from "../lib/review/store.svelte";
  import { arrowTarget, regrid, snapped } from "../lib/review/grid";
  import * as GL from "../lib/review/timeline";
  import { shiftOptions, textShift, toneShiftLabel, transposeLabel, type SectionReport } from "../lib/review/messages";
  import { mmss } from "../lib/player/format";
  import { jobLabel } from "../lib/library/view";
  import type { ReviewData } from "../lib/types";
  import Timeline from "../components/editor/Timeline.svelte";
  import ConfirmPanel from "../components/editor/ConfirmPanel.svelte";
  import ZajednicaPanel from "../components/editor/ZajednicaPanel.svelte";
  import ChordDialog from "../components/editor/ChordDialog.svelte";
  import SectionDialog from "../components/editor/SectionDialog.svelte";
  import DeleteDialog from "../components/editor/DeleteDialog.svelte";
  import TextView from "../components/editor/TextView.svelte";
  import UzPjesmu from "../components/editor/UzPjesmu.svelte";
  import UzStrana from "../components/editor/UzStrana.svelte";
  import UzAlati from "../components/editor/UzAlati.svelte";
  import Kucanje from "../components/editor/Kucanje.svelte";
  import Tip from "../components/Tip.svelte";
  import AnalizaIzbor from "../components/AnalizaIzbor.svelte";
  import { upozorenje } from "../lib/player/analize";
  import type { Nivo } from "../lib/types";

  let { id, t, pogled }: { id: string; t?: number; pogled?: "uz" } = $props();

  const TAP_LATENCY = 0.05; // s, prosječno kašnjenje pritiska
  const store = new ReviewStore(untrack(() => id), { get: api.review, post: api.reviewPost }); // id se ne mijenja: App koristi {#key}
  const tr = new Transport();
  tr.onend = () => { playing = false; time = tr.time(); };

  let time = $state(0);
  let duration = $state(0);
  let playing = $state(false);
  let rate: 0.5 | 0.75 | 1 = $state(1);
  // Uz pjesmu je zadani pogled (i za „Ispravi ovdje“ iz playera, ?pogled=uz)
  let view: "uz" | "precizno" | "tekst" = $state(untrack(() => pogled) ?? "uz");
  let kucanje = $state(false); // Kucaj uz pjesmu (pogled Uz pjesmu): tipke vodi komponenta Kucanje
  let back: "uz" | "precizno" = "uz"; // pogled u koji se vraća poslije Teksta
  let proposal: { text: string; report: SectionReport } | null = $state(null);
  let tapping = $state(false);
  let tapIdx = -1;
  let chordOpen = $state(-1);
  let chordErr = $state("");
  let secOpen: { sec: number; name: string } | null = $state(null);
  let delOpen = $state(-1);
  let prepJob = $state("");
  let pasted = $state("");
  let pasteError = $state("");
  let timeline: Timeline | undefined = $state();
  let textView: TextView | undefined = $state();
  let uz: UzPjesmu | undefined = $state();

  const data = $derived(store.data);
  const pending = $derived(store.pending());
  const titleParts = $derived.by(() => {
    const folder = data?.song ?? id.split(":").slice(1).join(":");
    const i = folder.indexOf(" - ");
    return i < 0 ? { artist: "", title: folder } : { artist: folder.slice(0, i), title: folder.slice(i + 3) };
  });
  const anyDialog = $derived(chordOpen >= 0 || secOpen !== null || delOpen >= 0);
  const nowIdx = $derived(data ? data.chords.findIndex((c) => time >= c.s && time < c.e) : -1);
  const nowSection = $derived(data && nowIdx >= 0 && data.chords[nowIdx].sec >= 0 ? data.lines[data.chords[nowIdx].sec] : null);

  let raf = 0;
  const tick = () => { time = tr.time(); if (tr.playing) raf = requestAnimationFrame(tick); };

  async function open() {
    await store.load();
    if (store.state !== "spremno") return;
    if (store.data?.reviewed) store.say("Ova pjesma je već potvrđena. Izmjene i ponovna potvrda prave novu verziju (stara ide u arhivu).");
    store.loadVocal();
    try {
      await tr.load({ audio: api.songUrl(id, "audio") });
      duration = tr.duration;
      const at = untrack(() => t); // iz playera: isto mjesto u pjesmi
      if (at !== undefined) {
        seek(Math.min(at, duration));
        await settle();
        uz?.reveal();
      }
    } catch (e) {
      store.say(`Zvuk se ne može učitati: ${(e as Error).message}`, "err");
    }
  }
  open();

  const unsaved = () => store.dirty || (view === "tekst" && !!textView?.changed());
  const unload = (e: BeforeUnloadEvent) => { if (unsaved()) e.preventDefault(); };
  addEventListener("beforeunload", unload);
  guard.leave = () => !unsaved() || confirm("Imaš nespremljene izmjene. Napustiti editor bez spremanja?");
  onDestroy(() => {
    guard.leave = null;
    removeEventListener("beforeunload", unload);
    cancelAnimationFrame(raf);
    tr.dispose();
    tr.ctx.close();
  });

  async function play() {
    if (tr.playing) return;
    await tr.play();
    playing = true;
    raf = requestAnimationFrame(tick);
  }
  function pause() { tr.pause(); playing = false; time = tr.time(); }
  const toggle = () => (tr.playing ? pause() : play());
  function seek(t: number) { tr.seek(t); time = tr.time(); }
  function setRate(r: 0.5 | 0.75 | 1) { rate = r; tr.setRate(r); }
  function listen(i: number) { store.selected = i; seek(Math.max(0, store.data!.chords[i].s - 1)); timeline?.reveal(i); play(); }

  async function saveLyrics() {
    pasteError = "";
    try {
      await api.reviewPost(id, "tekst", { text: pasted });
      store.needsText = false;
      await prepare();
    } catch (e) {
      pasteError = (e as Error).message;
    }
  }

  async function prepare() {
    try {
      await follow((await api.startJob(id, "priprema")).id);
    } catch (e) {
      prepJob = (e as Error).message;
    }
  }
  // Startna analiza (admin, spec 2026-12-11-aktivna-analiza): akordi u editoru kreću od nje. Nacrt ili prijedlog
  // iz stare startne se arhivira i pravi iznova, pa se prije toga pita; bez pregleda se samo postavi.
  const startna = $derived(store.izbor ? (store.izbor.osnova ?? store.izbor.aktivna ?? null) : null);
  async function setStartna(n: Nivo) {
    if (store.state === "spremno" && startna && !confirm(upozorenje(startna, n))) return;
    try {
      if (tr.playing) pause();
      const r = await api.setOsnova(id, n);
      if (store.izbor) store.izbor = { ...store.izbor, aktivna: r.aktivna, osnova: r.osnova };
      store.status = null; // poruke o starom nacrtu više ne važe
      if (r.posao) await follow(r.posao.id);
      else await open();
    } catch (e) {
      if (store.state === "spremno") store.say((e as Error).message, "err");
      else prepJob = (e as Error).message;
    }
  }

  async function follow(jobId: string) {
    try {
      prepJob = "Pripremam pregled…";
      for (;;) {
        await new Promise((r) => setTimeout(r, 1000));
        const j = (await api.jobs()).find((x) => x.id === jobId);
        if (!j || j.state === "gotovo") break;
        if (j.state === "radi") prepJob = `${jobLabel(j)}…`;
        if (j.state === "greska" || j.state === "otkazano") {
          prepJob = j.error ?? "Priprema nije uspjela.";
          if (store.state === "spremno") await store.load(); // stari nacrt je arhiviran: pokaži stvarno stanje
          return;
        }
      }
      prepJob = "";
      await open();
    } catch (e) {
      prepJob = (e as Error).message;
    }
  }

  // --- Akcije trake (iste poruke kao stari pregled) ---
  function move(dir: 1 | -1, fine: boolean) {
    const d = store.data!, sel = store.selected;
    if (sel <= 0) { store.say("Izaberi akord (ne prvi) čiji početak pomjeraš.", "err"); return; }
    const t = arrowTarget(d.beat_grid, d.chords[sel].s, dir, fine);
    if (GL.setBoundary(d.chords, sel, t)) { d.chords[sel].confirmed = true; store.touch(); seek(Math.max(0, t - 1)); }
    else store.say("Granica ne može preći susjedni akord. Za veći pomak koristi kucanje.", "err");
  }
  function tapAt() {
    const d = store.data!;
    if (tapIdx >= d.chords.length) { store.say("Kucanje je stiglo do kraja pjesme."); stopTap(); return; }
    const t = snapped(d.beat_grid, tr.time() - TAP_LATENCY);
    if (GL.pushBoundary(d.chords, tapIdx, t)) {
      d.chords[tapIdx].confirmed = true; store.selected = tapIdx; tapIdx++; store.touch();
      store.say(`Kucanje: sljedeći je ${d.chords[tapIdx]?.c ?? "kraj"}. Esc za kraj.`);
    } else store.say(`Udarac u ${t.toFixed(2)} s nije primijenjen: ne stanu svi akordi do kraja pjesme.`, "err");
  }
  function startTap() {
    tapping = true; tapIdx = GL.tapStartIndex(store.data!.chords, tr.time());
    store.say(`Kucanje: razmaknica na početak akorda ${store.data!.chords[tapIdx]?.c ?? ""} i svakog sljedećeg. Esc za kraj.`);
    play();
  }
  function stopTap() { tapping = false; }
  function textEdge(fn: typeof GL.setTextStart, what: string) {
    const d = store.data!, t = snapped(d.beat_grid, tr.time());
    if (fn(d.chords, t)) { store.selected = -1; store.touch(); store.say(`${what} u ${t.toFixed(2)} s.`); }
    else store.say(`${what}: to mjesto je iza susjednog akorda; pomjeri reprodukciju bliže.`, "err");
  }
  function nextFlag() {
    const ch = store.data!.chords;
    const i = ch.findIndex((c, k) => k > store.selected && c.flag && !c.confirmed);
    const j = i >= 0 ? i : ch.findIndex((c) => c.flag && !c.confirmed);
    if (j < 0) { store.say("Nema više označenih akorada."); return; }
    store.selected = j; seek(Math.max(0, ch[j].s - 1)); timeline?.reveal(j);
  }
  function confirmChord() {
    const d = store.data!, i = GL.confirmTarget(d.chords, playing, tr.time(), store.selected);
    if (i < 0) { store.say(playing ? "Sada svira dio van teksta; tu nema šta potvrditi." : "Izaberi akord koji potvrđuješ.", "err"); return; }
    d.chords[i].confirmed = true; store.selected = i; store.touch();
    store.say(`Potvrđen ${d.chords[i].c} (${mmss(d.chords[i].s)}).`);
  }
  function doDelete(i: number) {
    const c = store.data!.chords[i], label = c.c, at = mmss(c.s);
    const k = store.remove(i);
    if (k < 0) { store.say("Zadnji akord se ne može izbrisati.", "err"); return; }
    store.say(`Izbrisan ${label} (${at}); vrijeme je preuzeo ${store.data!.chords[k].c}. Izbaci ga i iz akordi.txt kad stigneš.`);
  }
  function deleteChord() {
    const d = store.data!, i = GL.confirmTarget(d.chords, playing, tr.time(), store.selected);
    if (i < 0) { store.say(playing ? "Sada svira dio van teksta; tu nema šta izbrisati." : "Izaberi akord koji brišeš.", "err"); return; }
    if (!d.chords[i].confirmed) { doDelete(i); return; }
    pause(); store.selected = i; delOpen = i;
  }
  function confirmAll() {
    if (pending && !confirm(`Potvrditi sve akorde, i ${pending} označenih s „?“?`)) return;
    const k = GL.confirmAll(store.data!.chords); store.touch();
    store.say(`Potvrđeno ${k} akorada. Spremi nacrt ili potvrdi pjesmu.`);
  }
  function grid(f: 2 | 0.5) { store.data!.beat_grid = regrid(store.data!.beat_grid, f); store.touch(); }
  async function save(confirmSong: boolean) {
    try {
      const path = await store.save(confirmSong);
      store.say(confirmSong ? `Potvrđeno i spremljeno: ${path}` : `Nacrt spremljen: ${path}`);
    } catch (e) { store.say((e as Error).message, "err"); }
  }

  // --- Dijalozi i server ---
  function openChord(i: number) {
    const c = store.data!.chords[i];
    if (c.c === "X") { store.say("Dio van teksta nema akord u akordi.txt. Prvo pomjeri početak ili kraj teksta.", "err"); return; }
    chordErr = ""; chordOpen = i;
  }
  async function saveChord(label: string) {
    const i = chordOpen;
    if (label === store.data!.chords[i].c) { chordOpen = -1; return; }
    try {
      store.apply(await store.post<ReviewData>("chord", { k: store.realIndex(i), label }));
      chordOpen = -1;
      const t = tr.time();
      store.selected = store.data!.chords.findIndex((c) => c.c !== "X" && c.s <= t + 1e-6 && t < c.e);
      store.loadVocal();
      const sh = textShift(store.data!.transpose);
      store.say(`Akord je sad ${transposeLabel(label, 0)}${sh ? ` (u akordi.txt ${transposeLabel(label, sh)})` : ""}. akordi.txt sačuvan. Spremi nacrt.`);
    } catch (e) { chordErr = (e as Error).message; }
  }
  async function sectionSolo(solo: boolean) {
    const s = secOpen!; secOpen = null;
    try { openProposal(await store.post("sections/solo", { sec: s.sec, solo })); }
    catch (e) { store.say((e as Error).message, "err"); }
  }
  async function boundary(sec: number, k: number) {
    try { openProposal(await store.post("sections/boundary", { sec, k })); }
    catch (e) { store.say((e as Error).message, "err"); }
  }
  function openProposal(r: { text: string; report: SectionReport }) {
    if (view === "tekst" && textView?.changed() && !confirm("Zatvoriti editor bez primjene izmjena?")) return;
    proposal = r;
    if (view !== "tekst") back = view;
    view = "tekst";
  }
  function openText() {
    if (view === "tekst") return;
    if (tapping) stopTap();
    proposal = null;
    back = view;
    view = "tekst";
  }
  function toView(v: "uz" | "precizno") {
    kucanje = false;
    if (view === "tekst" && textView?.changed() && !confirm("Zatvoriti editor bez primjene izmjena?")) return;
    if (tapping) stopTap();
    proposal = null;
    view = v;
  }
  function applied(summary: Summary) {
    const m = applyMessage(summary);
    store.say(m.text, m.kind);
    proposal = null;
    view = back;
    store.loadVocal();
  }
  const shiftNote = $derived.by(() => {
    if (!data) return "";
    const sh = textShift(data.transpose), o = shiftOptions(data.chords).find((x) => x.value === sh);
    return sh ? `Akordi u ovom tekstu su ${o?.text ?? toneShiftLabel(sh)} u odnosu na snimak. Traka iznad pokazuje akorde kako se čuju.`
      : "Akordi u ovom tekstu su u tonalitetu snimka.";
  });
  async function shift(value: number) {
    try {
      store.data = await store.post<ReviewData>("chart/transpose", { shift: value });
      store.say(value ? `akordi.txt je sad ${toneShiftLabel(value)} u odnosu na snimak. Traka i referenca su ostale u tonalitetu snimka.`
        : "akordi.txt je sad u tonalitetu snimka.");
    } catch (e) { store.say((e as Error).message, "err"); }
  }

  function onkey(e: KeyboardEvent) {
    const el = e.target as HTMLElement;
    if (kucanje && view === "uz") return;
    if (store.data && view === "uz" && !anyDialog && !document.querySelector("dialog[open]")) {
      // razmaknica pušta / pauzira, osim dok se kuca u polju (oznaka akorda, tekst riječi); ostale tipke vodi UzPjesmu
      if (e.code === "Space" && !el.closest("input, select, textarea")) { e.preventDefault(); if (!e.repeat) toggle(); }
      return;
    }
    if (!store.data || view !== "precizno" || anyDialog || document.querySelector("dialog[open]")) return;
    if (el.closest("input, select, textarea")) return;
    if (e.code === "Space") { e.preventDefault(); if (e.repeat) return; if (tapping) tapAt(); else toggle(); }
    else if (e.key === "Escape" && tapping) stopTap();
    else if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); move(e.key === "ArrowRight" ? 1 : -1, e.shiftKey); }
    else if (e.key === "Backspace" || e.key === "Delete") { e.preventDefault(); deleteChord(); }
    else if (e.key === "Enter") { e.preventDefault(); confirmChord(); }
  }

  function chordRow(chords: [number, string][]): string {
    let row = "";
    for (const [col, lab] of chords) row = row.padEnd(col) + lab + " ";
    return row;
  }
</script>

<svelte:window onkeydown={onkey} />

<div class="top">
  <div>
    <p class="label">Akordi i tekst</p>
    <h1>{titleParts.title}</h1>
    <p class="muted">{titleParts.artist ? `${titleParts.artist} · ` : ""}Uređivanje: kao vlasnik mijenjaš akorde direktno.</p>
  </div>
  <a class="btn back" href={href({ name: "player", id, t: time })}><span class="icon" aria-hidden="true">arrow_back</span>Nazad u player <span class="muted">na {mmss(time)}</span></a>
</div>

{#if store.state === "ucitavam"}
  <p class="muted" role="status">Učitavam pregled…</p>
{:else if store.state === "priprema"}
  <section class="panel box">
    {#if store.needsText && !prepJob}
      <p class="label">Zalijepi tekst pjesme</p>
      <p class="muted hint">Samo tekst, stih po red, bez akorada (nazivi dijelova kao [Refren] su neobavezni). Program nađe kad se pjeva svaka riječ i stavi akorde koje prepozna iznad riječi; ti ih poslije provjeriš ovdje.</p>
      <textarea class="lyrics" bind:value={pasted} wrap="off" spellcheck="false" aria-label="Tekst pjesme"></textarea>
      {#if pasteError}<p class="err" role="alert">{pasteError}</p>{/if}
      <button class="btn pri" type="button" disabled={!pasted.trim()} onclick={saveLyrics}>Spremi tekst i pripremi pregled</button>
    {:else}
      <p>Pregled ove pjesme još nije pripremljen: program poravna akordi.txt sa snimkom (oko minut). Ako akordi.txt ima samo tekst, prvo nađe kad se pjeva koja riječ i predloži akorde iznad riječi (nekoliko minuta).</p>
      {#if store.izbor?.analize && store.izbor.analize.length > 1}
        <dl class="izbor"><AnalizaIzbor analize={store.izbor.analize} aktivna={startna} desno={false} disabled={!!prepJob} onchange={setStartna} /></dl>
      {/if}
      {#if prepJob}<p class="muted" role="status">{prepJob}</p>{:else}<button class="btn pri" type="button" onclick={prepare}>Pripremi pregled</button>{/if}
    {/if}
  </section>
{:else if store.state === "greska"}
  <p class="err" role="alert">{store.error}</p>
{:else if data}
  <div class="modes">
    <button type="button" class="btn" onclick={toggle}><span class="icon fill">{playing ? "pause" : "play_arrow"}</span>{playing ? "Pauza" : "Poslušaj od kursora"}</button>
    <span class="time">{mmss(time)} <span class="muted">/ {mmss(duration)}</span></span>
    {#if view === "uz"}
      <label class="muted rate" title="Sporija reprodukcija za teža mjesta; ton se ne mijenja">Brzina
        <select value={String(rate)} onchange={(e) => setRate(+e.currentTarget.value as 0.5 | 0.75 | 1)}>
          <option value="0.5">50 %</option><option value="0.75">75 %</option><option value="1">100 %</option></select></label>
      <span class="muted hint">Razmaknica: sviraj / pauza</span>
    {/if}
    <span class="sp"></span>
    {#if store.izbor?.analize && store.izbor.analize.length > 1}
      <dl class="izbor"><AnalizaIzbor analize={store.izbor.analize} aktivna={startna} disabled={!!prepJob} onchange={setStartna} /></dl>
    {/if}
    {#if prepJob}<span class="muted" role="status">{prepJob}</span>{/if}
    <div class="seg" role="group" aria-label="Pogled">
      <button type="button" aria-pressed={view === "uz"} onclick={() => toView("uz")}>Uz pjesmu</button>
      <button type="button" aria-pressed={view === "tekst"} onclick={openText}>Tekst</button>
      <button type="button" aria-pressed={view === "precizno"} onclick={() => toView("precizno")}>Precizno</button>
    </div>
    <Tip label="Pogled Uz pjesmu" text="Isti prikaz kao u playeru. Klik na akord ga mijenja, pomjera ili briše; klik na riječ ispravlja tekst ili početak riječi; „+“ iznad riječi bez akorda dodaje akord. Pjesma svira i dok ispravljaš." />
  </div>

  {#if store.status}<p class="status {store.status.kind}" role="status">{store.status.text}</p>{/if}

  <div class="cols">
    <section class="main" aria-label="Editor">
      {#if view === "uz"}
        {#if kucanje}
          <Kucanje {store} {time} {playing} onseek={seek} onplay={play} onpause={pause} ondone={() => (kucanje = false)} />
        {:else}
          <UzAlati {store} onkucaj={() => { kucanje = true; store.say("Kucanje: razmaknica pušta pjesmu, pa svaki pritisak označi početak sljedećeg akorda."); }} />
          <UzPjesmu bind:this={uz} {store} {time} {playing} onseek={seek} onplay={play} onpause={pause} />
        {/if}
      {:else if view === "precizno"}
        <div class="bar">
          <label class="muted" title="Sporija reprodukcija za teža mjesta; ton se ne mijenja">Brzina
            <select value={String(rate)} onchange={(e) => setRate(+e.currentTarget.value as 0.5 | 0.75 | 1)}>
              <option value="0.5">50 %</option><option value="0.75">75 %</option><option value="1">100 %</option></select></label>
          <button class="btn" class:on={tapping} aria-pressed={tapping} onclick={() => (tapping ? stopTap() : startTap())}
            title="Od mjesta reprodukcije: svaki pritisak razmaknice postavlja početak sljedećeg akorda. Esc za kraj.">Kucaj od ovdje</button>
          <button class="btn" onclick={() => textEdge(GL.setTextStart, "Tekst počinje")} title="Prvi akord iz teksta počinje ovdje; prije je dio van teksta">Tekst počinje ovdje</button>
          <button class="btn" onclick={() => textEdge(GL.setTextEnd, "Tekst završava")} title="Zadnji akord iz teksta završava ovdje; poslije je dio van teksta">Tekst završava ovdje</button>
          <button class="btn" onclick={nextFlag} title="Skoči na sljedeći akord s „?“ (nesiguran) i pusti od sekunde prije njega">Sljedeći označeni</button>
          <button class="btn" onclick={confirmChord} title="Akord je dobar: skida „?“ (Enter). Dok pjesma svira, potvrđuje akord koji se upravo čuje; u pauzi izabrani.">Potvrdi akord</button>
          <button class="btn" onclick={deleteChord} title="Akord ne postoji u snimku: izbriši ga (Backspace). Njegovo vrijeme preuzme prethodni akord. Dok pjesma svira, briše akord koji se upravo čuje; u pauzi izabrani.">Izbriši akord</button>
          <button class="btn" onclick={confirmAll} title="Svi akordi iz teksta su dobri: skida „?“ sa svih odjednom">Potvrdi sve</button>
          <button class="btn" onclick={openText}
            title="Otvori akordi.txt (tekst i akorde) u editoru. Akord koji tamo izbrišeš, dodaš ili promijeniš mijenja se i na traci; ostala vremena i potvrde ostaju.">Uredi tekst i akorde</button>
          <span class="label" title="Crtice ispod akorada su udarci (dobe). Na njih se lijepe kucanje, povlačenje ivica i strelice. Mreža se ne ocjenjuje.">Mreža</span>
          <button class="btn sq" onclick={() => grid(2)} title="Udvostruči mrežu: doda crticu između svake dvije. Kad su crtice duplo rjeđe od doba koje čuješ.">×2</button>
          <button class="btn sq" onclick={() => grid(0.5)} title="Prepolovi mrežu: ostavi svaku drugu crticu. Kad su crtice duplo gušće od doba koje čuješ.">÷2</button>
        </div>
        <Timeline bind:this={timeline} {store} {time} {playing} {duration} onseek={seek} onchord={openChord}
          onsection={(s) => (secOpen = s)} onboundary={boundary} />
        {#if nowSection}
          <section class="lyrics" aria-label="Tekst trenutnog dijela">
            <p class="label">{nowSection.name}</p>
            {#each nowSection.lines as l}
              {@const row = chordRow(l.chords)}
              <pre>{#if row}<span class="cl">{row}</span>{"\n"}{/if}{l.lyric ?? ""}</pre>
            {/each}
          </section>
        {/if}
        <p class="help muted">
          Klik na akord: skok i izbor. Dupli klik: promijeni akord (upisuje se i u akordi.txt, u tonalitetu teksta). Povuci lijevu ili desnu ivicu akorda da ga proširiš ili suziš: susjed se skrati, a sa <kbd>Shift</kbd> se gura i sljedeće akorde. Ivica se lijepi za udarac; <kbd>Alt</kbd> bez lijepljenja.
          <kbd>←</kbd>/<kbd>→</kbd> pomjera početak izabranog akorda za dobu, <kbd>Shift</kbd> za četvrtinu dobe.
          Svira li se uvod ili kraj kojeg nema u tekstu: pusti do mjesta gdje tekst počinje (završava) i klikni „Tekst počinje ovdje“ („Tekst završava ovdje“).
          <kbd>Backspace</kbd> briše akord koji ne postoji (vrijeme preuzme prethodni); potvrđen akord se briše tek uz potvrdu.
          <kbd>Enter</kbd> potvrđuje akord: dok pjesma svira onaj koji se čuje, u pauzi izabrani. <kbd>Razmaknica</kbd> pušta/pauzira; u kucanju postavlja početak sljedećeg akorda. <kbd>Esc</kbd> izlazi iz kucanja.
        </p>
      {:else}
        {#key proposal}
          <TextView bind:this={textView} {store} {proposal} {shiftNote} onapplied={applied} oncancel={() => { proposal = null; view = back; }} />
        {/key}
      {/if}
    </section>

    <aside aria-label="Detalji">
      <section class="panel box">
        <h2 class="label">Uređuješ direktno {#if store.dirty}<span class="dirty">· nespremljene izmjene</span>{/if}</h2>
        <p class="muted">Izmjene ulaze u nacrt kad ga spremiš; potvrđena pjesma ulazi u mjerenje (eval.py).</p>
        <label class="shift" title="Za koliko je tekst (akordi.txt, pjesmarica, izvoz) pomjeren u odnosu na snimak. Važi samo za tekst: traka, vremena i referenca za mjerenje ostaju u tonalitetu snimka. Promjena odmah upisuje akordi.txt (stara verzija ide u .arhiva).">
          Tekst prema snimku
          <select value={String(textShift(data.transpose))} onchange={(e) => shift(+e.currentTarget.value)}>
            {#each shiftOptions(data.chords) as o}<option value={String(o.value)}>{o.text}</option>{/each}
          </select>
        </label>
        <div class="row">
          <button class="btn" type="button" onclick={() => save(false)} title="Spremi trenutno stanje u ground_truth kao nacrt; sljedeći put editor nastavlja odavde">Spremi nacrt</button>
          <button class="btn pri" type="button" disabled={pending > 0} onclick={() => save(true)}
            title="Sve je provjereno: pjesma ulazi u mjerenje (eval.py). Moguće tek kad nema akorada s „?“.">{pending ? `Potvrdi pjesmu (još ${pending})` : "Potvrdi pjesmu"}</button>
        </div>
      </section>
      <ZajednicaPanel {id} {store} onlisten={(t) => { seek(Math.max(0, t - 1)); play(); }} />
      {#if view === "uz"}
        <UzStrana {store} onlisten={(t) => { seek(Math.max(0, t - 1)); play(); }} onshow={(i) => uz?.show(i)} />
      {:else}
        <ConfirmPanel {store} onlisten={listen} onreveal={(i) => { seek(Math.max(0, store.data!.chords[i].s - 1)); timeline?.reveal(i); }} />
      {/if}
    </aside>
  </div>

  <ChordDialog chord={chordOpen >= 0 ? data.chords[chordOpen] : null} transpose={data.transpose} error={chordErr}
    onsave={saveChord} onclose={() => (chordOpen = -1)} />
  <SectionDialog section={secOpen} suggested={!!secOpen && store.vocal.includes(secOpen.sec)} onsolo={sectionSolo} onclose={() => (secOpen = null)} />
  <DeleteDialog chord={delOpen >= 0 ? data.chords[delOpen] : null} onclose={() => (delOpen = -1)}
    onyes={() => { const i = delOpen; delOpen = -1; doDelete(i); }} />
{/if}

<style>
  .top { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 12px; margin-bottom: 16px; }
  .top p { margin: 0; }
  h1 { margin: 2px 0; font-family: var(--f-head); font-weight: 700; font-size: 30px; line-height: 1.1; }
  .btn { min-height: 40px; }
  .btn.on { background: var(--text); color: var(--bg); }
  .btn.sq { min-width: 40px; justify-content: center; padding: 0 8px; }
  .modes { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 12px; }
  .icon.fill { font-variation-settings: "FILL" 1; }
  .time { font-variant-numeric: tabular-nums; font-weight: 600; }
  .sp { flex: 1; }
  .back { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; text-decoration: none; }
  .rate { display: flex; align-items: center; gap: 8px; font-size: 13px; }
  .hint { font-size: 13px; }
  .izbor { margin: 0 8px 0 0; }
  .seg { display: inline-flex; border: 1px solid var(--line); border-radius: 8px; overflow: hidden; }
  .seg button { min-height: 40px; padding: 0 16px; border: none; background: transparent; cursor: pointer; }
  .seg button[aria-pressed="true"] { background: var(--text); color: var(--bg); font-weight: 600; }
  .status { margin: 0 0 12px; padding: 8px 12px; border-radius: 8px; }
  .status.ok { background: #1d2b1a; border: 1px solid var(--ok); }
  .status.err { background: #3a1d17; border: 1px solid var(--accent); }
  .cols { display: flex; flex-wrap: wrap; gap: 18px; align-items: flex-start; }
  .main { flex: 999 1 640px; min-width: 0; }
  aside { flex: 1 1 300px; display: flex; flex-direction: column; gap: 14px; }
  .bar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 12px; background: var(--panel); border-radius: 10px; }
  .bar label { display: flex; align-items: center; gap: 8px; font-size: 13px; }
  select { min-height: 40px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--bg); color: var(--text); font: inherit; }
  .lyrics { padding: 8px 0 16px; }
  .lyrics pre { margin: 0 0 10px; font: 16px/1.35 var(--f-mono); white-space: pre; overflow-x: auto; }
  .lyrics .cl { color: var(--accent); font-weight: 600; }
  .help { font-size: 13px; }
  kbd { border: 1px solid var(--line); border-radius: 4px; padding: 0 5px; font-family: inherit; }
  .box { padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  .box p { margin: 0; font-size: 14px; }
  .box .hint { font-size: 13px; }
  .lyrics { width: 100%; height: 45vh; resize: vertical; box-sizing: border-box; padding: 10px 12px;
    background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px/1.5 var(--f-mono); }
  .box .btn.pri { align-self: flex-start; }
  .dirty { color: var(--accent); text-transform: none; letter-spacing: 0; font-weight: 500; }
  .shift { display: flex; flex-direction: column; gap: 4px; font-size: 13px; color: var(--muted); }
  .row { display: flex; flex-wrap: wrap; gap: 8px; }
  .err { color: var(--err); }
</style>
