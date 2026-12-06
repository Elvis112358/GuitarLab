<script lang="ts">
  // Verzija pjesme: akordi i tekst po dijelovima i taktovima, dijagrami, glas.
  // Kolaborator predlaže akorde za takt; vlasnik usvaja/odbija, mijenja vidljivost i poziva kolaboratore.
  import ChordDiagram from "../../components/ChordDiagram.svelte";
  import { barExists, hasLyrics, parseChords, usedChords, youtubeLabel } from "../doc";
  import { message, refreshCounts, server, session } from "../state.svelte";
  import type { Osoba, Prijedlog, Verzija } from "../types";

  let { id }: { id: number } = $props();

  let v = $state<Verzija | null>(null);
  let error = $state("");
  let notice = $state("");
  let proposals = $state<Prijedlog[]>([]);
  let collaborators = $state<(Osoba & { prihvaceno: boolean })[]>([]);
  let busy = $state(false);

  // prijedlog (kolaborator)
  let selected = $state<{ dio: number; takt: number } | null>(null);
  let chordText = $state("");
  let reason = $state("");
  let formError = $state("");
  // poziv (vlasnik)
  let inviteEmail = $state("");

  const role = $derived(v?.uloga ?? null);
  const isOwner = $derived(role === "vlasnik");
  const isCollab = $derived(role === "kolaborator");
  const chords = $derived(v?.doc ? usedChords(v.doc) : []);
  const lyrics = $derived(v?.doc ? hasLyrics(v.doc) : false);
  const waiting = $derived(proposals.filter((p) => p.status === "na_cekanju"));
  const waitingAt = $derived.by(() => {
    const m = new Map<string, number>();
    for (const p of waiting) m.set(`${p.dio}:${p.takt}`, (m.get(`${p.dio}:${p.takt}`) ?? 0) + 1);
    return m;
  });

  async function load() {
    try {
      v = await server.call<Verzija>("GET", `/api/versions/${id}`);
      error = "";
      if (selected && !barExists(v.doc, selected)) selected = null; // nova revizija je kraća
      if (v.uloga === "vlasnik" || v.uloga === "kolaborator") {
        const [p, c] = await Promise.all([
          server.call<{ prijedlozi: Prijedlog[] }>("GET", `/api/versions/${id}/proposals`),
          server.call<{ kolaboratori: (Osoba & { prihvaceno: boolean })[] }>("GET", `/api/versions/${id}/collaborators`),
        ]);
        proposals = p.prijedlozi;
        collaborators = c.kolaboratori;
      } else {
        proposals = [];
        collaborators = [];
      }
    } catch (e) {
      error = message(e);
    }
  }

  const uid = $derived(session.user?.id ?? null);
  $effect(() => {
    void uid; // ponovo učitaj poslije prijave/odjave (uloga se mijenja), ne pri obnovi tokena
    load();
  });

  async function act(fn: () => Promise<unknown>, done = "") {
    busy = true; notice = "";
    try {
      await fn();
      notice = done;
    } catch (e) {
      notice = message(e);
    } finally {
      busy = false;
    }
  }

  const vote = () => act(async () => {
    if (!v) return;
    const r = v.moj_glas
      ? await server.call<{ glasova: number; moj_glas: boolean }>("DELETE", `/api/votes/verzija/${v.id}`)
      : await server.call<{ glasova: number; moj_glas: boolean }>("PUT", "/api/votes", { vrsta: "verzija", id: v.id });
    v.glasova = r.glasova;
    v.moj_glas = r.moj_glas;
  });

  const acceptInvite = () => act(async () => {
    await server.call("POST", `/api/versions/${id}/collaborators/prihvati`);
    await load();
  }, "Sad si kolaborator na ovoj verziji: klikni takt da predložiš akorde.");

  function pick(dio: number, takt: number) {
    if (!v?.doc) return;
    selected = { dio, takt };
    chordText = v.doc.dijelovi[dio].taktovi[takt].akordi.join(" ");
    reason = "";
    formError = "";
  }

  async function propose(e: SubmitEvent) {
    e.preventDefault();
    if (!selected) return;
    const novi = parseChords(chordText);
    if (!novi) {
      formError = "Upiši 1–8 akorada razmakom (npr. Em G7), svaki do 12 znakova.";
      return;
    }
    busy = true; formError = "";
    try {
      const p = await server.call<Prijedlog>("POST", `/api/versions/${id}/proposals`,
        { dio: selected.dio, takt: selected.takt, novi, obrazlozenje: reason.trim() });
      proposals = [...proposals, p];
      selected = null;
      notice = "Prijedlog je poslan vlasniku.";
    } catch (err) {
      formError = message(err);
    } finally {
      busy = false;
    }
  }

  const decide = (p: Prijedlog, ok: boolean) => act(async () => {
    try {
      await server.call("POST", `/api/proposals/${p.id}/${ok ? "usvoji" : "odbij"}`, ok ? undefined : {});
    } finally {
      await load(); // i kad je zastario (409): lista i akordi su svježi
      refreshCounts();
    }
  }, ok ? "Prijedlog je usvojen (nova revizija)." : "Prijedlog je odbijen.");

  const setFlag = (key: "javno" | "tekst_javno", box: HTMLInputElement) => act(async () => {
    try {
      const r = await server.call<Verzija>("PATCH", `/api/versions/${id}`, { [key]: box.checked });
      if (v) { v.javno = r.javno; v.tekst_javno = r.tekst_javno; }
    } catch (e) {
      box.checked = !box.checked; // kvačica pokazuje stanje na serveru, ne neuspjelu izmjenu
      throw e;
    }
  });

  async function invite(e: SubmitEvent) {
    e.preventDefault();
    const email = inviteEmail.trim();
    if (!email) return;
    await act(async () => {
      await server.call("POST", `/api/versions/${id}/collaborators`, { email });
      inviteEmail = "";
      await load();
    }, "Poziv je poslan (vidi ga u obavještenjima).");
  }

  const removeCollab = (c: Osoba) => act(async () => {
    await server.call("DELETE", `/api/versions/${id}/collaborators/${c.id}`);
    await load();
  });

  function where(p: Prijedlog): string {
    const part = v?.doc?.dijelovi[p.dio];
    return `${part ? part.naziv : `Dio ${p.dio + 1}`} · takt ${p.takt + 1}`;
  }

  const STATUS: Record<Prijedlog["status"], string> = { na_cekanju: "na čekanju", usvojen: "usvojen", odbijen: "odbijen" };
</script>

{#if error}
  <p class="error" role="alert">{error}</p>
{:else if !v}
  <p class="muted" role="status">Učitavam…</p>
{:else}
  <header class="head">
    <div>
      <p class="label">{v.song.izvodjac}</p>
      <h1>{v.song.naziv}</h1>
      <p class="muted">
        Verzija: {v.vlasnik?.ime ?? "?"}{v.tonalitet ? ` · ${v.tonalitet}` : ""}{v.bpm ? ` · ${Math.round(v.bpm)} BPM` : ""}
        · revizija {v.revizija}{v.javno ? "" : " · privatno"}
        · <a href="#/pjesma/{v.song.id}">sve verzije</a>
      </p>
      {#if v.youtube}
        <p class="muted">Snimak: <a href={v.youtube} target="_blank" rel="noopener noreferrer">{youtubeLabel(v)}</a></p>
      {/if}
    </div>
    <div class="actions">
      {#if !session.user}
        <a class="btn" href="#/prijava"><span class="icon" aria-hidden="true">thumb_up</span>{v.glasova} · prijavi se za glas</a>
      {:else if isOwner}
        <span class="chip"><span class="icon" aria-hidden="true">thumb_up</span>{v.glasova}</span>
      {:else}
        <button class="btn" class:pri={v.moj_glas} type="button" disabled={busy} onclick={vote} aria-pressed={v.moj_glas}>
          <span class="icon" aria-hidden="true">thumb_up</span>{v.glasova} · {v.moj_glas ? "povuci glas" : "glasaj"}
        </button>
      {/if}
    </div>
  </header>

  {#if notice}<p class="notice" role="status">{notice}</p>{/if}

  {#if role === "pozvan"}
    <div class="panel invite">
      <p>{v.vlasnik?.ime ?? "Vlasnik"} te poziva da budeš kolaborator na ovoj verziji: predlažeš akorde po taktu, a vlasnik odlučuje.</p>
      <button class="btn pri" type="button" disabled={busy} onclick={acceptInvite}>Prihvati poziv</button>
    </div>
  {/if}

  {#if chords.length}
    <section class="chords" aria-label="Akordi u pjesmi">
      {#each chords as c (c)}<figure><figcaption>{c}</figcaption><ChordDiagram label={c} width={84} /></figure>{/each}
    </section>
  {/if}

  {#if !lyrics && !v.tekst_javno && !isOwner && !isCollab}
    <p class="muted">Vlasnik je objavio samo akorde, bez teksta pjesme.</p>
  {/if}

  {#if isCollab}<p class="muted wide-only">Klikni takt da predložiš druge akorde.</p>{/if}

  <div class="layout" class:side={isOwner || isCollab}>
    <section class="song">
      {#each v.doc?.dijelovi ?? [] as part, di (di)}
        <section class="part">
          <h2 class="label">{part.naziv}{part.instrumental ? " · instrumental" : ""}</h2>
          <ol class="bars">
            {#each part.taktovi as t, ti (ti)}
              <li>
                {#if isCollab}
                  <button type="button" class="bar pick" class:on={selected?.dio === di && selected?.takt === ti}
                    aria-label="Predloži akorde za {part.naziv}, takt {ti + 1}" onclick={() => pick(di, ti)}>
                    {@render body(t.akordi, t.tekst, waitingAt.get(`${di}:${ti}`) ?? 0)}
                  </button>
                {:else}
                  <div class="bar">{@render body(t.akordi, t.tekst, isOwner ? waitingAt.get(`${di}:${ti}`) ?? 0 : 0)}</div>
                {/if}
              </li>
            {/each}
          </ol>
          {#if isCollab && selected?.dio === di}
            <form class="panel propose wide-only" onsubmit={propose}>
              <p class="label">Prijedlog · {part.naziv} · takt {selected.takt + 1}
                (sad: {part.taktovi[selected.takt]?.akordi.join(" ") || "–"})</p>
              <label>Akordi <input bind:value={chordText} placeholder="npr. Em G7" maxlength="120" /></label>
              <label>Obrazloženje <textarea bind:value={reason} rows="2" maxlength="2000"
                placeholder="Šta se čuje, npr. bas ide na G"></textarea></label>
              {#if formError}<p class="error" role="alert">{formError}</p>{/if}
              <div class="row">
                <button class="btn pri" type="submit" disabled={busy}>Pošalji prijedlog</button>
                <button class="btn" type="button" onclick={() => (selected = null)}>Odustani</button>
              </div>
            </form>
          {/if}
        </section>
      {/each}
    </section>

    {#if isOwner || isCollab}
      <aside class="wide-only">
        {#if isOwner}
          <section class="panel box">
            <h2 class="label">Prijedlozi na čekanju ({waiting.length})</h2>
            {#if !waiting.length}<p class="muted">Nema prijedloga na čekanju.</p>{/if}
            {#each waiting as p (p.id)}
              <article class="prop">
                <p><strong>{where(p)}</strong> · {p.autor?.ime ?? "?"}</p>
                <p><s>{p.stari.join(" ") || "–"}</s> → <strong class="new">{p.novi.join(" ")}</strong></p>
                {#if p.obrazlozenje}<p class="muted">{p.obrazlozenje}</p>{/if}
                <div class="row">
                  <button class="btn pri" type="button" disabled={busy} onclick={() => decide(p, true)}>Usvoji</button>
                  <button class="btn" type="button" disabled={busy} onclick={() => decide(p, false)}>Odbij</button>
                </div>
              </article>
            {/each}
          </section>
          <section class="panel box">
            <h2 class="label">Objava</h2>
            <label class="check"><input type="checkbox" checked={v.javno} disabled={busy}
              onchange={(e) => setFlag("javno", e.currentTarget)} /> Javno u Zajednici</label>
            <label class="check"><input type="checkbox" checked={v.tekst_javno} disabled={busy}
              onchange={(e) => setFlag("tekst_javno", e.currentTarget)} /> Tekst pjesme vidljiv svima</label>
            <p class="muted small">Akorde mijenjaš u programu na računaru (objava nove revizije) ili usvajanjem prijedloga.</p>
          </section>
          <section class="panel box">
            <h2 class="label">Kolaboratori</h2>
            {#each collaborators as c (c.id)}
              <p class="row between">{c.ime}{c.prihvaceno ? "" : " (pozvan)"}
                <button class="btn small" type="button" disabled={busy} onclick={() => removeCollab(c)}>Ukloni</button></p>
            {:else}
              <p class="muted">Još nema kolaboratora.</p>
            {/each}
            <form class="row" onsubmit={invite}>
              <input type="email" bind:value={inviteEmail} placeholder="email korisnika" aria-label="Email kolaboratora" maxlength="320" />
              <button class="btn" type="submit" disabled={busy || !inviteEmail.trim()}>Pozovi</button>
            </form>
            <p class="muted small">Korisnik se mora bar jednom prijaviti u GuitarLab.</p>
          </section>
        {:else}
          <section class="panel box">
            <h2 class="label">Moji prijedlozi</h2>
            {#each proposals as p (p.id)}
              <article class="prop">
                <p><strong>{where(p)}</strong> · {STATUS[p.status]}</p>
                <p><s>{p.stari.join(" ") || "–"}</s> → <strong class="new">{p.novi.join(" ")}</strong></p>
                {#if p.razlog}<p class="muted">{p.razlog}</p>{/if}
              </article>
            {:else}
              <p class="muted">Još nema tvojih prijedloga.</p>
            {/each}
          </section>
        {/if}
      </aside>
    {/if}
  </div>
  {#if isOwner || isCollab}<p class="muted narrow-only">Prijedlozi i podešavanja su na širem ekranu (računar).</p>{/if}
{/if}

{#snippet body(akordi: string[], tekst: string, pending: number)}
  <span class="ch">{akordi.join(" ") || "–"}</span>
  {#if tekst}<span class="tx">{tekst}</span>{/if}
  {#if pending}<span class="badge" title="Prijedlozi na čekanju">{pending}</span>{/if}
{/snippet}

<style>
  .head { display: flex; flex-wrap: wrap; justify-content: space-between; align-items: end; gap: 12px 24px; margin-bottom: 16px; }
  h1 { font-family: var(--f-head); font-size: 44px; margin: 0; letter-spacing: .04em; line-height: 1; }
  .head p { margin: 4px 0; }
  .actions .icon { font-size: 18px; vertical-align: -3px; margin-right: 4px; }
  .notice { padding: 8px 12px; border-left: 3px solid var(--accent); background: var(--panel); }
  .invite { padding: 16px; display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between; margin-bottom: 16px; }
  .chords { display: flex; flex-wrap: wrap; gap: 8px; margin: 8px 0 20px; }
  .chords figure { margin: 0; display: grid; justify-items: center; }
  .chords figcaption { font-family: var(--f-head); font-size: 20px; letter-spacing: .03em; }
  .layout { display: grid; gap: 24px; }
  .layout.side { grid-template-columns: minmax(0, 1fr) 320px; }
  .part { margin-bottom: 20px; }
  .part h2 { margin: 0 0 8px; }
  .bars { list-style: none; padding: 0; margin: 0; display: grid; gap: 6px; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); }
  .bar {
    position: relative; display: grid; gap: 4px; align-content: start; width: 100%; min-height: 64px; padding: 8px 10px;
    border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: inherit; font: inherit; text-align: left;
  }
  .bar.pick { cursor: pointer; }
  .bar.pick:hover, .bar.pick:focus-visible { border-color: var(--accent); }
  .bar.on { border-color: var(--accent); box-shadow: inset 0 0 0 1px var(--accent); }
  .ch { font-family: var(--f-head); font-size: 22px; letter-spacing: .03em; }
  .tx { font-size: 14px; color: var(--muted); overflow-wrap: anywhere; }
  .badge {
    position: absolute; top: 6px; right: 6px; min-width: 20px; height: 20px; border-radius: 10px; padding: 0 6px;
    background: var(--panel-2); border: 1px dashed var(--muted); font-size: 12px; display: grid; place-items: center;
  }
  .propose { margin-top: 10px; padding: 14px; display: grid; gap: 10px; max-width: 520px; }
  .propose label { display: grid; gap: 4px; }
  input, textarea {
    background: var(--bg); color: inherit; border: 1px solid var(--line); border-radius: 6px; padding: 8px 10px; font: inherit; min-height: 40px;
  }
  aside { display: grid; gap: 16px; align-content: start; }
  .box { padding: 14px; display: grid; gap: 10px; }
  .box h2 { margin: 0; }
  .prop { border-top: 1px solid var(--line); padding-top: 8px; }
  .prop p { margin: 2px 0; }
  .new { color: var(--accent); }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .row input { flex: 1; min-width: 0; }
  .between { justify-content: space-between; margin: 0; }
  .check { display: flex; gap: 8px; align-items: center; }
  .small { font-size: 13px; }
  .btn.small { min-height: 32px; padding: 0 10px; }
  .error { color: var(--err); }
  .narrow-only { display: none; }
  @media (max-width: 760px) {
    .layout.side { grid-template-columns: 1fr; }
    .wide-only { display: none; }
    .narrow-only { display: block; }
    .bar.pick { pointer-events: none; }
    h1 { font-size: 34px; }
  }
</style>
