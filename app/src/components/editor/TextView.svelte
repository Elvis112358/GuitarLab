<script lang="ts">
  // Pogled Tekst: akordi.txt (ili prijedlog iz trake) u editoru; Primijeni ga upisuje i spaja s trakom.
  import { onDestroy, onMount } from "svelte";
  import FillDialog from "./FillDialog.svelte";
  import { errorLine, type ReviewStore, type Summary } from "../../lib/review/store.svelte";
  import { fillMessage, sectionMessage, type Message, type SectionReport } from "../../lib/review/messages";

  let { store, proposal, shiftNote, onapplied, oncancel }: {
    store: ReviewStore; proposal: { text: string; report: SectionReport } | null; shiftNote: string;
    onapplied: (summary: Summary) => void; oncancel: () => void;
  } = $props();

  let text = $state("");
  let loaded: string | null = $state(null); // null: prijedlog, još nije upisan nigdje
  let ready = $state(false);
  let check: Message | null = $state(null);
  let fillMsg = $state("");
  let leftover: string[] = $state([]);
  let beforeFill: string | null = $state(null);
  let err = $state("");
  let fillOpen = $state(false);
  let busy = $state(false);
  let area: HTMLTextAreaElement | undefined = $state();

  const longest = $derived(text.split("\n").reduce((m, l) => Math.max(m, l.length), 0));

  export function changed(): boolean {
    return ready && text !== loaded;
  }

  onMount(async () => {
    try {
      const p = proposal ?? undefined;
      const doc = await store.openText(p);
      text = doc.text;
      loaded = p ? null : doc.text;
      if (doc.report) {
        fillMsg = sectionMessage(doc.report);
        leftover = doc.report.visak ?? [];
      }
      ready = true;
      await Promise.resolve();
      area?.focus();
      area?.setSelectionRange(0, 0);
      if (doc.report) {
        const n = text.split("\n").findIndex((l) => l.trim() === `[${doc.report!.naziv}]`);
        if (n >= 0) markLine(n + 1);
      }
      runCheck(false);
    } catch (e) {
      err = (e as Error).message;
    }
  });

  // Provjera dok se kuca: ništa se ne upisuje, samo poruka ispod editora.
  let timer = 0, seq = 0;
  onDestroy(() => clearTimeout(timer));
  async function runCheck(mark: boolean) {
    const my = ++seq;
    try {
      const m = await store.check(text);
      if (my !== seq) return; // u međuvremenu je stigao noviji tekst
      check = m;
      if (mark && m.line) markLine(m.line);
    } catch (e) {
      if (my === seq) check = { kind: "err", text: (e as Error).message };
    }
  }
  function oninput() {
    clearTimeout(timer);
    timer = window.setTimeout(() => runCheck(false), 400);
  }

  function markLine(n: number) { // označi red n (od 1)
    if (!area) return;
    const lines = text.split("\n");
    const start = lines.slice(0, n - 1).reduce((a, l) => a + l.length + 1, 0);
    area.focus();
    area.setSelectionRange(start, start + (lines[n - 1] ?? "").length);
    area.scrollTop = Math.max(0, (n - 1) * 21 - area.clientHeight / 2);
  }

  async function fill(lyrics: string) {
    try {
      const r = await store.fill(text, lyrics);
      beforeFill = text;
      text = r.text;
      fillOpen = false;
      fillMsg = fillMessage(r.report);
      leftover = r.report.visak;
      area?.focus();
      runCheck(false);
    } catch (e) {
      fillOpen = false;
      err = (e as Error).message;
    }
  }
  function undoFill() {
    if (beforeFill === null) return;
    text = beforeFill;
    beforeFill = null;
    fillMsg = "Raspored poništen.";
    leftover = [];
    runCheck(false);
  }

  async function apply() {
    err = "";
    busy = true;
    try {
      const summary = await store.applyText(text);
      loaded = text;
      onapplied(summary);
    } catch (e) {
      err = (e as Error).message;
      const n = errorLine(err);
      if (n) markLine(n);
    } finally {
      busy = false;
    }
  }

  function cancel() {
    if (changed() && !confirm("Zatvoriti editor bez primjene izmjena?")) return;
    oncancel();
  }
</script>

<section class="panel box" aria-label="Tekst i akordi">
  <p class="label">Tekst i akordi (akordi.txt)</p>
  <p class="shift">{shiftNote}</p>
  <p class="muted hint">Tekst je raspisan: gdje stih fali, ispod reda akorada stoji <code>…</code>; zamijeni ga stihom. Iznad stiha bez akorada stoji red <code>-</code> (akord se drži); upiši u njega akorde ako se tu mijenjaju. Dijelovi koji imaju samo akorde dobili su raspored redova iz dijela s istim akordima. Red ispod prozora odmah kaže mijenja li se išta na traci. Akord koji ovdje izbrišeš, dodaš ili promijeniš mijenja se i na traci (novi i promijenjeni dobiju „?“); ostala vremena i potvrde ostaju. Primijeni upisuje akordi.txt bez nepopunjenih <code>…</code> i <code>-</code> (stara verzija ide u .arhiva).</p>
  {#if !ready && !err}
    <p class="muted">Učitavam akordi.txt…</p>
  {:else if ready}
    <textarea bind:this={area} bind:value={text} {oninput} wrap="off" spellcheck="false" aria-label="Tekst i akordi"
      style:width="min(100%, calc({Math.max(longest, 40) + 3}ch + 26px))"
      onkeydown={(e) => { if (e.key === "Escape") { e.preventDefault(); cancel(); } }}></textarea>
    <p class="check {check?.kind ?? ''}" aria-live="polite">{check?.text ?? ""}</p>
    {#if fillMsg}<p class="fill" aria-live="polite">{fillMsg}</p>{/if}
    {#if leftover.length}
      <details class="left"><summary>Stihovi bez mjesta</summary><pre>{leftover.join("\n")}</pre></details>
    {/if}
  {/if}
  {#if err}<p class="err" role="alert">{err}</p>{/if}
  <div class="row">
    <button type="button" class="btn" disabled={!ready} onclick={() => (fillOpen = true)}
      title="Zalijepi cijeli tekst pjesme: stihovi koji već postoje se prepoznaju, a ostali redom upišu u prazna mjesta „…“, s akordima na istom slogu kao u dijelu s istim akordima. Ništa se ne upisuje u fajl dok ne klikneš Primijeni.">Zalijepi cijeli tekst</button>
    <button type="button" class="btn" disabled={!ready} onclick={() => runCheck(true)}
      title="Provjeri tekst bez upisa: greška označi svoj red, inače piše šta bi se promijenilo na traci">Provjeri</button>
    <span class="sep"></span>
    {#if beforeFill !== null}
      <button type="button" class="btn" onclick={undoFill} title="Vrati tekst editora kakav je bio prije rasporeda">Poništi raspored</button>
    {/if}
    <button type="button" class="btn" onclick={cancel}>Odustani</button>
    <button type="button" class="btn pri" disabled={!ready || busy} onclick={apply}>Primijeni</button>
  </div>
</section>

<FillDialog open={fillOpen} onfill={fill} onclose={() => (fillOpen = false)} />

<style>
  .box { padding: 16px 18px; }
  .box > p { margin: 0 0 8px; }
  .shift { color: var(--text); }
  .hint { font-size: 13px; }
  code { font-family: var(--f-mono); }
  textarea { display: block; min-height: 52vh; max-width: 100%; box-sizing: border-box; resize: vertical; padding: 10px 12px; margin: 0 0 8px;
    background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 8px; font: 14px/1.5 var(--f-mono); tab-size: 4; }
  textarea:focus { outline: 1px solid var(--accent); }
  .check { min-height: 1.2em; font-size: 14px; color: var(--muted); }
  .check.warn { color: var(--text); }
  .check.err, .err { color: var(--err); }
  .fill { font-size: 14px; }
  .left { margin: 0 0 8px; font-size: 14px; }
  .left pre { max-height: 20vh; overflow: auto; margin: 6px 0 0; padding: 8px; background: var(--bg); border: 1px solid var(--line); border-radius: 8px; font: 13px/1.4 var(--f-mono); }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .sep { flex: 1; }
</style>
