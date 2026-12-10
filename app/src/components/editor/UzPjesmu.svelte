<script lang="ts">
  // Pogled „Uz pjesmu“ u editoru (spec 2026-12-09, tačka 5; platno PjevanjeEditor): cijela pjesma kao u playeru,
  // a akord, riječ i takt se kliknu i isprave. Akordi i tekst idu u akordi.txt (rute uz/* u desktop/review.py),
  // početak riječi u rijeci.json (ruta rijeci/rijec). Vremena i prikaz dijeli s playerom (lib/player/lyrics.ts).
  import * as api from "../../lib/api";
  import { applyMessage, type ReviewStore, type Summary } from "../../lib/review/store.svelte";
  import type { ReviewData, PlayerData } from "../../lib/types";
  import { currentLine, currentWord, lineLabel, playingChord, seekTarget, timedLines, type TimedLine } from "../../lib/player/lyrics";
  import { noticeIcon, noticeText } from "../../lib/player/poruka";
  import { canMoveTo, chordAbove, chordOptions, neighborWord, nudgeStart, startAt } from "../../lib/review/uzpjesmu";
  import * as GL from "../../lib/review/timeline";
  import Tip from "../Tip.svelte";

  let { store, time, playing, onseek, onplay, onpause }: { store: ReviewStore; time: number; playing: boolean;
    onseek: (t: number) => void; onplay: () => void; onpause: () => void } = $props();

  type Sel = { kind: "chord"; li: number; ci: number } | { kind: "bar"; li: number; ci: number }
    | { kind: "new"; li: number; word: number } | { kind: "word"; li: number; word: number };

  const data = $derived(store.data!);
  const lines = $derived(timedLines(data));
  const cur = $derived(currentLine(lines, time));
  const now = $derived(playingChord(data, time));
  const hasTimes = $derived(!!data.words);

  let sel = $state<Sel | null>(null);
  let label = $state("");
  let text = $state("");
  let err = $state("");
  let busy = $state(false);
  let dragging: { li: number; ci: number } | null = null;
  const rows: HTMLDivElement[] = [];

  const selLine = $derived(sel ? lines[sel.li] ?? null : null);
  const selChord = $derived(sel && (sel.kind === "chord" || sel.kind === "bar") ? selLine?.chords[sel.ci] ?? null : null);
  const selWord = $derived(!sel ? -1 : sel.kind === "chord" || sel.kind === "bar" ? selChord?.word ?? -1 : sel.word);
  const wordText = $derived(selLine && selWord >= 0 ? selLine.words[selWord]?.text ?? "" : "");
  const options = $derived.by(() => {
    if (!sel || sel.kind === "word") return [];
    if (selChord) return chordOptions(selChord.label);
    const w = selLine?.words[selWord];
    const at = w ? playingChord(data, w.s + 0.01) : -1; // za nov akord: ono što analiza čuje na toj riječi
    return at >= 0 && data.chords[at].c !== "X" ? chordOptions(data.chords[at].c) : [];
  });

  // dok svira, trenutni stih je na sredini (ne dok je panel otvoren: ispravka ima prednost)
  $effect(() => {
    if (!playing || sel) return;
    const el = rows[cur];
    if (!el) return;
    el.scrollIntoView({ block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });

  /** Skrol do reda (Editor ga zove poslije skoka na vrijeme iz playera). */
  export function reveal(i: number = cur) {
    rows[Math.max(0, i)]?.scrollIntoView({ block: "center" });
  }

  /** Otvori panel akorda `chordIdx` (indeks u data.chords), npr. iz panela Nesigurni akordi. */
  export function show(chordIdx: number) {
    for (const [li, l] of lines.entries()) {
      const ci = l.chords.findIndex((c) => c.chord === chordIdx);
      if (ci >= 0) { pick({ kind: l.bars ? "bar" : "chord", li, ci }); reveal(li); return; }
    }
    store.say("Taj akord nije u tekstu (dio van teksta).", "err");
  }

  function pick(s: Sel) {
    onpause();
    err = "";
    sel = s;
    const l = lines[s.li];
    if (s.kind === "chord" || s.kind === "bar") label = l.chords[s.ci].label;
    else if (s.kind === "new") label = "";
    else text = l.words[s.word].text;
  }
  function close() { sel = null; err = ""; }

  /** POST rute koja vraća nove podatke editora; false kad server odbije (poruka ide u panel). */
  async function run(route: string, body: Record<string, unknown>): Promise<Summary | false> {
    busy = true;
    err = "";
    try {
      return store.apply(await store.post<ReviewData & { summary?: Summary }>(route, body));
    } catch (e) {
      err = (e as Error).message;
      return false;
    } finally {
      busy = false;
    }
  }

  /** Poslije pomjeranja ili dodavanja: akord počinje s riječi (kad riječ ima pravo vrijeme) i potvrđen je. */
  function alignTo(li: number, word: number) {
    const l = lines[li], c = l?.chords.find((x) => x.word === word);
    if (!c || c.chord === null) return;
    const at = startAt(l, word); // nastavak spojenog akorda ili riječ bez vremena: početak na traci ostaje
    if (at && !GL.setBoundary(data.chords, at.chord, at.s))
      store.say("Akord je pomjeren u tekstu, a početak na traci je ostao: riječ je preblizu susjednom akordu.", "err");
    data.chords[c.chord].confirmed = true;
    store.touch();
  }

  async function moveTo(li: number, ci: number, word: number) {
    if (busy) return; // drugi pritisak strelice dok prvi još radi: ne šalji izmjenu iz starog stanja
    const l = lines[li];
    if (!canMoveTo(l, ci, word)) { err = "Akord ide samo na slobodnu riječ između susjednih akorada."; return; }
    const res = await run("uz/move", { sec: l.sec, li: l.li, ci, word });
    if (res === false) return;
    alignTo(li, word);
    store.say(`${l.chords[ci].label} je sad iznad „${l.words[word].text}“. akordi.txt sačuvan. Spremi nacrt.`);
  }
  function step(dir: -1 | 1) {
    if (!sel || sel.kind !== "chord" || !selLine || !selChord || selChord.word === null) return;
    const w = neighborWord(selLine, selChord.word, dir);
    if (w === null) { err = dir < 0 ? "Lijevo nema slobodne riječi prije susjednog akorda." : "Desno nema slobodne riječi prije susjednog akorda."; return; }
    moveTo(sel.li, sel.ci, w);
  }

  async function remove() {
    if (!sel || sel.kind !== "chord" || !selLine) return;
    const l = selLine, gone = l.chords[sel.ci].label;
    const res = await run("uz/delete", { sec: l.sec, li: l.li, ci: sel.ci });
    if (res === false) return;
    close();
    const m = applyMessage(res);
    store.say(m.kind === "ok" ? `Obrisan ${gone}; vrijeme je preuzeo susjedni akord. ${m.text}` : m.text, m.kind);
  }

  function listen(t: number) { onseek(Math.max(0, t)); onplay(); }
  function listenSel() {
    if (selChord && selChord.chord !== null) listen(data.chords[selChord.chord].s - 1);
    else if (selLine && selWord >= 0) listen(selLine.words[selWord].s - (sel?.kind === "word" ? 0.5 : 1));
  }

  async function submit() {
    if (!sel || !selLine || busy) return;
    const li = sel.li, l = selLine;
    if (sel.kind === "word") {
      const w = l.words[sel.word];
      if (text.trim() !== w.text) {
        const res = await run("uz/word", { sec: l.sec, li: l.li, word: sel.word, text: text.trim() });
        if (res === false) return;
        store.say(`Riječ je sad „${text.trim()}“. akordi.txt sačuvan.`);
      }
      close();
      return;
    }
    const lab = label.trim();
    if (!lab) { err = "Upiši oznaku akorda ili izaberi prijedlog."; return; }
    if (sel.kind === "new") {
      const word = sel.word;
      const res = await run("uz/add", { sec: l.sec, li: l.li, word, label: lab });
      if (res === false) return;
      alignTo(li, word);
      store.say(`Dodan ${lab} iznad „${l.words[word].text}“. akordi.txt sačuvan. Spremi nacrt.`);
    } else {
      const c = l.chords[sel.ci];
      if (c.chord === null) { err = "Ovaj akord nije na traci: ispravi ga u pogledu Tekst."; return; }
      if (lab !== c.label) {
        const res = await run("chord", { k: store.realIndex(c.chord), label: lab });
        if (res === false) return;
        store.say(`Akord je sad ${lab}. akordi.txt sačuvan. Spremi nacrt.`);
      } else {
        data.chords[c.chord].confirmed = true;
        store.touch();
      }
    }
    close();
    onseek(seekTarget(lines[li]));
    onplay();
  }

  async function nudge(dir: -1 | 1) {
    if (!sel || sel.kind !== "word" || !selLine || busy) return;
    const r = nudgeStart(selLine, sel.word, dir);
    if (!r) { err = "Riječ ne može preći susjednu riječ."; return; }
    busy = true;
    err = "";
    try {
      const res = await store.post<Pick<PlayerData, "words" | "words_notice">>("rijeci/rijec",
        { sec: selLine.sec, li: selLine.li, word: sel.word, s: r.s, e: r.e });
      data.words = res.words;
      data.words_notice = res.words_notice;
    } catch (e) {
      err = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  function addAbove() {
    if (!sel || sel.kind !== "word") return;
    const k = chordAbove(lines[sel.li], sel.word);
    pick(k === null ? { kind: "new", li: sel.li, word: sel.word } : { kind: "chord", li: sel.li, ci: k });
  }

  async function closeNotice() {
    data.words_notice = null;
    try { await api.closeWordsNotice(store.id); } catch (e) { console.warn("poruka o vremenima riječi:", e); }
  }

  function onkey(e: KeyboardEvent) {
    if (!sel) return;
    if (e.key === "Escape") { e.preventDefault(); close(); return; }
    const el = e.target as HTMLElement;
    if (el.closest("input, select, textarea")) return; // u polju strelice pomjeraju kursor, a Enter šalje formu
    if (sel.kind === "chord" && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { e.preventDefault(); step(e.key === "ArrowLeft" ? -1 : 1); }
    else if (e.key === "Enter" && !el.closest("button, a")) { e.preventDefault(); submit(); }
  }

  /** „?“ kao na traci (Precizno): nesiguran i još nepotvrđen. */
  const unsure = (c: TimedLine["chords"][number]) => c.flag && c.chord !== null && !data.chords[c.chord]?.confirmed;

  function wordState(l: TimedLine, i: number, k: number): "now" | "sung" | "" {
    if (i !== cur) return i < cur ? "sung" : "";
    if (l.whole) return "sung";
    const w = currentWord(l, time);
    if (k === w && time < l.words[k].e) return "now";
    return k <= w ? "sung" : "";
  }

  function drop(li: number, word: number) {
    const d = dragging;
    dragging = null;
    if (!d) return;
    if (d.li !== li) { store.say("Akord se povlači samo unutar svog stiha.", "err"); return; }
    sel = { kind: "chord", li, ci: d.ci };
    moveTo(li, d.ci, word);
  }
</script>

<svelte:window onkeydown={onkey} />

{#if data.words_notice}
  <!-- program je sam popravio oštećena vremena riječi (tools/rijeci.py); obavijest, ne greška -->
  <div class="notice" role="status">
    <span class="icon" aria-hidden="true">{noticeIcon(data.words_notice)}</span>
    <p>{noticeText(data.words_notice)}</p>
    <button type="button" class="btn" onclick={closeNotice}>U redu</button>
  </div>
{/if}

<section class="uz" aria-label="Tekst i akordi uz pjesmu">
  {#each lines as l, i (i)}
    <div class="row" class:cur={i === cur} bind:this={rows[i]}>
      {#if l.first}<span class="head">{l.name}</span>{/if}
      <button type="button" class="seek" aria-label="Sviraj od ovog stiha" title="Sviraj od ovog stiha" onclick={() => listen(seekTarget(l))}>
        <span class="icon fill" aria-hidden="true">play_arrow</span></button>
      {#if l.bars}
        <div class="bars">
          {#each l.chords as c, ci}
            <button type="button" class="bar-ch" class:on={c.chord !== null && c.chord === now} class:flag={unsure(c)}
              class:picked={sel?.li === i && sel.kind === "bar" && sel.ci === ci} aria-label="Takt {c.label}{unsure(c) ? ', nesiguran' : ''}"
              onclick={() => pick({ kind: "bar", li: i, ci })}>{c.label}</button>
          {/each}
        </div>
      {:else}
        <div class="words">
          {#each l.words as w, k}
            {@const above = l.chords.map((c, ci) => ({ c, ci })).filter((x) => x.c.word === k)}
            <span class="w" role="group" aria-label={w.text} ondragover={(e) => { if (dragging) e.preventDefault(); }}
              ondrop={(e) => { e.preventDefault(); drop(i, k); }}>
              <span class="chs">
                {#each above as { c, ci }}
                  <button type="button" class="ch" class:on={c.chord !== null && c.chord === now} class:flag={unsure(c)}
                    class:picked={sel?.li === i && sel.kind === "chord" && sel.ci === ci} draggable="true"
                    aria-label="Akord {c.label} iznad „{w.text}“{unsure(c) ? ', nesiguran' : ''}"
                    ondragstart={(e) => { dragging = { li: i, ci }; e.dataTransfer?.setData("text/plain", c.label); }}
                    ondragend={() => (dragging = null)}
                    onclick={() => pick({ kind: "chord", li: i, ci })}>{c.label}{#if unsure(c)}<span class="q" aria-hidden="true">?</span>{/if}</button>
                {/each}
                {#if !above.length}
                  <button type="button" class="add" aria-label="Dodaj akord iznad „{w.text}“" onclick={() => pick({ kind: "new", li: i, word: k })}>+</button>
                {/if}
              </span>
              <button type="button" class="tx {wordState(l, i, k)}" class:low={w.low && !w.est}
                class:picked={sel?.li === i && sel.kind === "word" && sel.word === k}
                aria-label="Riječ „{w.text}“{w.low && !w.est ? ', za provjeru' : ''}" onclick={() => pick({ kind: "word", li: i, word: k })}>{w.text}</button>
            </span>
          {/each}
        </div>
      {/if}

      {#if sel && sel.li === i}
        <div class="panel" role="dialog" aria-label={sel.kind === "word" ? "Riječ" : "Akord iznad riječi"}>
        <form onsubmit={(e) => { e.preventDefault(); submit(); }}>
          {#if sel.kind === "word"}
            <p class="ph"><b>Riječ „{wordText}“</b> <span class="muted">{lineLabel(lines, i)}</span>
              <Tip label="Riječ" text="Ispravi tekst riječi. Ranije / kasnije pomjera početak za 0,05 s kad boja kasni ili žuri." /></p>
            {#if l.words[sel.word]?.low && !l.words[sel.word]?.est}
              <p class="note">Poravnanje ove riječi nije sigurno (razvučen slog ili prateći vokal). Poslušaj i pomjeri početak ako boja kasni ili žuri.</p>
            {/if}
            <div class="line">
              <label>Tekst <input class="word" bind:value={text} aria-label="Tekst riječi" autocomplete="off" spellcheck="false" /></label>
              <span class="muted gap">Počinje</span>
              <button type="button" class="btn" disabled={!hasTimes || busy} onclick={() => nudge(-1)}><span class="icon" aria-hidden="true">fast_rewind</span>ranije</button>
              <button type="button" class="btn" disabled={!hasTimes || busy} onclick={() => nudge(1)}>kasnije<span class="icon" aria-hidden="true">fast_forward</span></button>
            </div>
            {#if !hasTimes}<p class="note">Vremena riječi nema: poravnaj tekst s vokalom.</p>{/if}
            <div class="line">
              <button type="button" class="btn" onclick={listenSel}><span class="icon" aria-hidden="true">volume_up</span>Poslušaj riječ</button>
              <button type="button" class="btn" onclick={addAbove}><span class="icon" aria-hidden="true">add</span>Dodaj akord iznad</button>
              <span class="sp"></span>
              <button type="button" class="btn" onclick={close}>Zatvori</button>
              <button type="submit" class="btn pri" disabled={busy}><span class="icon" aria-hidden="true">check</span>Potvrdi</button>
            </div>
          {:else}
            <p class="ph"><b>{sel.kind === "bar" ? "Akord u taktu" : sel.kind === "new" ? `Nov akord iznad „${wordText}“` : `Akord iznad „${wordText}“`}</b>
              <span class="muted">{lineLabel(lines, i)}</span>
              <Tip label="Akord" text="Izaberi prijedlog analize ili upiši oznaku. Strelice ← → pomjeraju akord na susjednu riječ, Enter potvrđuje i pjesma svira dalje od ovog stiha." /></p>
            {#if selChord && unsure(selChord) && options.length > 1}<p class="note">Analiza nije sigurna: {options[0]} ili {options[1]}?</p>{/if}
            <div class="line">
              <label>Akord <input class="lab" bind:value={label} aria-label="Oznaka akorda" autocomplete="off" spellcheck="false" /></label>
              {#if options.length}<span class="muted">Prijedlozi analize:</span>{/if}
              {#each options as o}
                <button type="button" class="opt" aria-pressed={label === o} onclick={() => (label = o)}>{o}</button>
              {/each}
            </div>
            <div class="line">
              <button type="button" class="btn" onclick={listenSel}><span class="icon" aria-hidden="true">volume_up</span>Poslušaj</button>
              {#if sel.kind === "chord"}
                <button type="button" class="btn" disabled={busy} onclick={() => step(-1)}><span class="icon" aria-hidden="true">west</span>Na riječ lijevo</button>
                <button type="button" class="btn" disabled={busy} onclick={() => step(1)}>Na riječ desno<span class="icon" aria-hidden="true">east</span></button>
                <button type="button" class="btn" disabled={busy} onclick={remove}><span class="icon" aria-hidden="true">delete</span>Obriši</button>
              {/if}
              <span class="sp"></span>
              <button type="button" class="btn" onclick={close}>Zatvori</button>
              <button type="submit" class="btn pri" disabled={busy}><span class="icon" aria-hidden="true">check</span>Potvrdi i sviraj dalje</button>
            </div>
            {#if sel.kind === "chord"}
              <p class="muted small">Akord se može i povući mišem na drugu riječ. Strelice ← → pomjeraju označeni akord, Enter potvrđuje.</p>
            {/if}
          {/if}
          {#if err}<p class="err" role="alert">{err}</p>{/if}
        </form>
        </div>
      {/if}
    </div>
  {/each}
</section>

<style>
  .notice { display: flex; flex-wrap: wrap; align-items: center; gap: 10px 14px; margin-bottom: 10px; padding: 10px 12px 10px 14px;
    border-radius: 8px; background: var(--panel); border: 1px solid var(--line); }
  .notice .icon { color: var(--muted); }
  .notice p { margin: 0; flex: 1 1 420px; font-size: 14px; }
  .uz { display: flex; flex-direction: column; gap: 2px; padding: 12px; border-radius: 12px; border: 1px solid var(--line); }
  .row { position: relative; display: flex; flex-direction: column; align-items: flex-start; gap: 2px; padding: 8px 60px 8px 14px;
    border-radius: 10px; border: 1px solid transparent; }
  .row.cur { background: var(--panel); border-color: var(--line); }
  .head { font: 700 11px var(--f-body); text-transform: uppercase; letter-spacing: .14em; color: var(--muted); margin-bottom: 2px; }
  .seek { position: absolute; right: 10px; top: 8px; width: 36px; height: 36px; border-radius: 50%; border: 1px solid var(--line);
    background: transparent; color: var(--muted); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
  .seek:hover { color: var(--text); }
  .icon.fill { font-variation-settings: "FILL" 1; }
  .words { display: flex; flex-wrap: wrap; align-items: flex-end; column-gap: 12px; row-gap: 4px; }
  .w { display: inline-flex; flex-direction: column; align-items: flex-start; }
  .chs { display: inline-flex; align-items: center; gap: 3px; min-height: 30px; }
  .ch { display: inline-flex; align-items: center; gap: 4px; min-height: 28px; padding: 0 6px; margin-left: -6px; border-radius: 6px;
    border: 1px solid transparent; background: transparent; color: var(--text); font: 700 20px/1.15 var(--f-head); cursor: pointer; }
  .ch:hover { border-color: var(--line); }
  .ch.on { background: var(--chord-now); color: var(--bg); }
  .ch.flag { outline: 1.5px dashed var(--muted); outline-offset: 1px; }
  .q { display: inline-flex; align-items: center; justify-content: center; width: 17px; height: 17px; border-radius: 50%;
    border: 1.5px dashed currentColor; font: 700 11px var(--f-body); }
  .add { min-width: 28px; height: 26px; border-radius: 6px; border: 1px dashed var(--muted); background: transparent; color: var(--muted);
    font: 600 15px var(--f-body); cursor: pointer; opacity: 0; }
  .w:hover .add, .add:focus-visible { opacity: 1; }
  .tx { padding: 0 4px; margin-left: -4px; border-radius: 5px; border: 1px solid transparent; background: transparent; color: var(--text);
    font: 22px/1.25 var(--f-body); white-space: pre; cursor: pointer; }
  .tx:hover { border-color: var(--line); }
  .tx.sung { color: var(--accent); }
  .tx.now { background: var(--accent); color: var(--bg); }
  .tx.low { text-decoration: underline dotted var(--muted); text-decoration-thickness: 2px; text-underline-offset: 5px; }
  .picked { border-color: var(--text) !important; }
  .bars { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .bar-ch { display: inline-flex; align-items: center; justify-content: center; min-width: 56px; min-height: 36px; padding: 2px 10px;
    border-radius: 6px; border: 1px solid var(--line); background: transparent; color: var(--text); font: 700 20px/1.2 var(--f-head); cursor: pointer; }
  .bar-ch.on { background: var(--chord-now); border-color: var(--chord-now); color: var(--bg); }
  .bar-ch.flag { border-style: dashed; }
  .panel { margin-top: 10px; width: 100%; box-sizing: border-box; padding: 14px 16px; border-radius: 10px; background: var(--bg);
    border: 1px solid var(--text); }
  .panel form { display: flex; flex-direction: column; gap: 12px; }
  .panel p { margin: 0; }
  .ph { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; }
  .note { font-size: 14px; color: var(--muted); }
  .small { font-size: 13px; }
  .line { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .line label { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--muted); }
  .line .gap { margin-left: 8px; font-size: 13px; }
  input { min-height: 40px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--panel); color: var(--text); }
  input.lab { width: 90px; font: 600 16px var(--f-mono); }
  input.word { width: 200px; font: 500 16px var(--f-body); }
  .btn { min-height: 40px; display: inline-flex; align-items: center; gap: 6px; }
  .btn .icon { font-size: 20px; }
  .btn.pri { background: var(--accent); border-color: var(--accent); color: var(--bg); font-weight: 600; }
  .opt { min-height: 40px; padding: 0 12px; border-radius: 8px; border: 1px solid var(--line); background: transparent; color: var(--text);
    font: 700 20px var(--f-head); cursor: pointer; }
  .opt[aria-pressed="true"] { background: var(--text); color: var(--bg); border-color: var(--text); }
  .sp { flex: 1; }
  .err { color: var(--err); }
</style>
