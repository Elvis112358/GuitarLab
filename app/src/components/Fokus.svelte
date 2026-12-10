<script lang="ts">
  // Fokus mod (platno: Fokus): sloj preko cijelog programa u istom playeru, pa zvuk, pozicija, petlja i brzina idu
  // dalje. Ostaju samo sada / sljedeće, doba u taktu, tab, tekst, pauza i stop. Razmaknicu i Esc vodi Player.
  import type { Chord, Layer, PlayerData } from "../lib/types";
  import type { TokenRef } from "../lib/player/lyrics";
  import { nowAndNext } from "../lib/player/chords";
  import { chordHint, noteHint, noteName, noteWindow } from "../lib/player/neck";
  import { layerDef, layerNotes, layerThreshold, namedLayers } from "../lib/player/layers";
  import { beatInBar, beatsUntil, dobe } from "../lib/player/beats";
  import { keyName } from "../lib/library/view";
  import { mmss, secs } from "../lib/player/format";
  import LayerSwitch from "./LayerSwitch.svelte";
  import Tab from "./Tab.svelte";
  import Lyrics from "./Lyrics.svelte";

  let { data, chords, layer, onlayer, time, duration, playing, rate, loopA, loopB, phase, active, ontoggle, onstop, onseek,
    gpTrack = 0, izvor = null }: {
    data: PlayerData; chords: Chord[]; layer: Layer; onlayer: (l: Layer) => void; time: number; duration: number;
    gpTrack?: number; izvor?: string | null;
    playing: boolean; rate: number; loopA: number | null; loopB: number | null; phase: number; active: TokenRef | null;
    ontoggle: () => void; onstop: () => void; onseek: (t: number) => void;
  } = $props();

  const nn = $derived(nowAndNext(chords, time, 1));
  const notes = $derived(layerNotes(layer, data, gpTrack, izvor));
  const dimBelow = $derived(layerThreshold(layer, data));
  const win = $derived(noteWindow(notes, time, 1));
  const beat = $derived(beatInBar(data.beats, phase, time));

  const now = $derived.by(() => {
    if (layer === "akordi") return nn.now ? { name: nn.now.c, hint: chordHint(nn.now.c), dim: false } : null;
    if (!win.now.length) return null;
    return { name: win.now.map((n) => noteName(n.gp)).join(" "), hint: noteHint(win.now[0]),
      dim: win.now.every((n) => (n.c ?? 1) < dimBelow) };
  });
  const next = $derived.by(() => {
    if (layer === "akordi") {
      const n = nn.next[0];
      if (!n) return null;
      const b = beatsUntil(data.beats, time, n.chord.s);
      return { name: n.chord.c, hint: b ? `za ${dobe(b)}` : `za ${secs(n.in)}` };
    }
    const n = win.next[0];
    return n ? { name: noteName(n.gp), hint: noteHint(n) } : null;
  });
  const status = $derived([
    loopA !== null && loopB !== null ? `Petlja ${mmss(loopA)}–${mmss(loopB)}` : "",
    `brzina ${Math.round(rate * 100)}%`,
  ].filter(Boolean).join(", "));

  // pravi modalni dijalog: preglednik drži ostatak stranice (i traku navigacije) van dohvata tipke Tab
  let dlg: HTMLDialogElement;
  let pauseBtn: HTMLButtonElement;
  $effect(() => {
    if (!dlg.open) dlg.showModal();
    pauseBtn?.focus();
  });
</script>

<!-- Esc vodi Player (stop), pa dijalog ne zatvara sam sebe -->
<dialog bind:this={dlg} class="fokus" aria-label="Fokus mod" oncancel={(e) => e.preventDefault()}>
  <header>
    <p class="muted"><strong>{data.title}</strong> {keyName(data.key)}{data.tempo ? `, ${data.tempo} BPM` : ""}</p>
    <LayerSwitch {layer} onchange={onlayer} big layers={namedLayers(data, izvor)} />
    <span class="muted small">{status.charAt(0).toUpperCase() + status.slice(1)}</span>
  </header>

  <div class="body">
    <div class="now">
      <div>
        <p class="muted small">Sada</p>
        <p class="big" class:dim={now?.dim} style:color={layerDef(layer).boja}>{now?.name ?? "–"}</p>
        <p class="muted">{now?.hint || " "}</p>
      </div>
      <div class="nxt">
        <p class="muted small">Sljedeće</p>
        <p class="mid">{next?.name ?? "–"}</p>
        <p class="muted">{next?.hint || " "}</p>
      </div>
      {#if beat !== null}
        <div class="beat">
          <span class="muted small">Doba {beat} od 4</span>
          <span class="dots" aria-hidden="true">{#each [1, 2, 3, 4] as b}<span class:on={b === beat}></span>{/each}</span>
        </div>
      {/if}
    </div>
    <Tab {layer} {chords} {notes} beats={data.beats} {time} {onseek} {dimBelow} />
    {#if data.lines?.length}<Lyrics lines={data.lines} {active} focus />{/if}
  </div>

  <footer>
    <button bind:this={pauseBtn} data-pauza class="round pri" type="button" aria-label={playing ? "Pauza" : "Nastavi"} onclick={ontoggle}>
      <span class="icon fill" aria-hidden="true">{playing ? "pause" : "play_arrow"}</span></button>
    <button class="round" type="button" aria-label="Stop, nazad na puni player" onclick={onstop}>
      <span class="icon fill" aria-hidden="true">stop</span></button>
    <span class="time">{mmss(time)} <span class="muted">/ {mmss(duration)}</span></span>
    <span class="muted small hint">{playing ? "Razmaknica: pauza, Esc: stop" : "Pauzirano"}</span>
  </footer>
</dialog>

<style>
  .big.dim { opacity: 0.35; }
  .fokus { position: fixed; inset: 0; width: 100%; height: 100%; max-width: none; max-height: none; margin: 0; padding: 0; border: 0;
    background: var(--bg); color: var(--text); flex-direction: column; overflow: auto; }
  .fokus[open] { display: flex; }
  .fokus::backdrop { background: var(--bg); }
  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 24px; padding: 14px clamp(16px, 3vw, 40px); }
  header p { margin: 0; }
  header strong { color: var(--text); font-weight: 600; }
  .body { flex: 1 1 auto; width: 100%; max-width: 1360px; margin: 0 auto; box-sizing: border-box; padding: 8px clamp(16px, 3vw, 40px) 24px;
    display: flex; flex-direction: column; gap: 28px; }
  .now { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 12px 40px; }
  .now p { margin: 0; }
  .small { font-size: 14px; }
  .big { font-family: var(--f-head); font-weight: 700; line-height: 1; font-size: 96px; }
  .mid { font-family: var(--f-head); font-weight: 700; line-height: 1; font-size: 48px; }
  .nxt { opacity: .9; }
  .beat { margin-left: auto; display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
  .dots { display: flex; gap: 8px; }
  .dots span { width: 14px; height: 14px; border-radius: 50%; border: 2px solid var(--muted); box-sizing: border-box; }
  .dots span.on { background: var(--accent); border-color: var(--accent); }
  footer { display: flex; align-items: center; gap: 16px; padding: 14px clamp(16px, 3vw, 40px); border-top: 1px solid var(--line); }
  .round { width: 56px; height: 56px; border-radius: 50%; border: 1px solid var(--line); background: var(--panel); color: var(--text);
    display: inline-flex; align-items: center; justify-content: center; cursor: pointer; }
  .round.pri { background: var(--accent); border-color: var(--accent); color: var(--bg); }
  .round .icon { font-size: 28px; }
  .icon.fill { font-variation-settings: "FILL" 1; }
  .time { font-variant-numeric: tabular-nums; font-weight: 600; font-size: 17px; }
  .time .muted { font-weight: 400; }
  .hint { margin-left: auto; }
</style>
