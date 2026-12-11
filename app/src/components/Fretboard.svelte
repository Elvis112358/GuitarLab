<script lang="ts">
  // Vrat gitare (0–15. prag, više kad analiza ima visoke note) s jednim slojem: hvat akorda i tonovi akorda, ili note melodije/basa koje sada zvuče
  // i sljedeće dvije. Mjere kao na platnu (Main): niska E dolje, visoka e gore. Pozicije nota dolaze iz analize.
  import type { Layer } from "../lib/types";
  import { neckAria, neckMarks, noteName, type NoteWin } from "../lib/player/neck";
  import { layerDef } from "../lib/player/layers";
  import { shapeFor } from "../lib/player/shapes";

  // dimBelow: nota sa sigurnošću (c) ispod ove granice je prigušena (nesigurna), ali se crta
  let { layer, chord, win, frets = 15, dimBelow = 0 }: {
    layer: Layer; chord: string | null; win: NoteWin; frets?: number; dimBelow?: number;
  } = $props();
  const dim = (n: { c?: number }) => (n.c ?? 1) < dimBelow;

  const X0 = 52, W = 1136;
  const FRETS = $derived(frets);
  const OPEN = [40, 45, 50, 55, 59, 64];
  const NAMES = ["E", "A", "D", "G", "B", "e"];
  const fretX = (f: number) => X0 + (W * (1 - 2 ** (-f / 12))) / (1 - 2 ** (-FRETS / 12));
  const noteX = (f: number) => (f === 0 ? 30 : (fretX(f - 1) + fretX(f)) / 2);
  const strY = (s: number) => 196 - 34 * s;
  const DOTS = $derived([3, 5, 7, 9, 15, 17].filter((f) => f <= FRETS));

  const marks = $derived(layer === "akordi" && chord ? neckMarks(chord, FRETS) : []);
  const barre = $derived.by(() => {
    const sh = layer === "akordi" && chord ? shapeFor(chord) : null;
    if (!sh || sh.barre === null) return null;
    const on = sh.frets.map((f, i) => (f === sh.barre ? i : -1)).filter((i) => i >= 0);
    return { x: noteX(sh.barre), y1: strY(on[on.length - 1]), y2: strY(on[0]) };
  });
  const color = $derived(layerDef(layer).boja ?? "var(--text)");
  const label = $derived(neckAria(layer, chord, win));
  const pc = (s: number, f: number) => noteName(OPEN[s] + f);
</script>

<svg viewBox="0 0 1200 230" role="img" aria-label={label}>
  <rect x="52" y="14" width="1136" height="194" rx="4" fill="var(--wood)" />
  {#each DOTS as f}<circle cx={noteX(f)} cy="111" r="5" fill="#F2EADB" fill-opacity=".22" />{/each}
  <circle cx={noteX(12)} cy="77" r="5" fill="#F2EADB" fill-opacity=".22" />
  <circle cx={noteX(12)} cy="145" r="5" fill="#F2EADB" fill-opacity=".22" />
  <rect x="47" y="14" width="6" height="194" fill="#D8CCB5" />
  {#each Array.from({ length: FRETS }, (_, i) => i + 1) as f}
    <line x1={fretX(f)} x2={fretX(f)} y1="14" y2="208" stroke="#8F9996" stroke-width="2" />
  {/each}
  {#each [1, 3, 5, 7, 9, 12, 15, 17].filter((f) => f <= FRETS) as f}
    <text x={noteX(f)} y="224" text-anchor="middle" font-size="13" fill="var(--muted)">{f}</text>
  {/each}
  {#each NAMES as n, s}
    <text x="12" y={strY(s) + 5} font-size="14" font-weight="600" fill="var(--muted)">{n}</text>
    <line x1="30" x2="1188" y1={strY(s)} y2={strY(s)} stroke="#D8CCB5" stroke-width={2.65 - 0.35 * s} />
  {/each}

  {#if layer === "akordi"}
    {#each marks.filter((m) => m.kind === "obris") as m}
      <circle cx={noteX(m.fret)} cy={strY(m.str)} r="8" fill="none" stroke="var(--text)" stroke-opacity=".55" stroke-width="1.5" />
    {/each}
    {#if barre}
      <rect x={barre.x - 13} y={barre.y1 - 13} width="26" height={barre.y2 - barre.y1 + 26} rx="13" fill="var(--text)" fill-opacity=".16" />
    {/if}
    {#each marks.filter((m) => m.kind !== "obris") as m}
      {#if m.kind === "x"}
        <text x="22" y={strY(m.str) + 5} text-anchor="middle" font-size="14" fill="var(--muted)">×</text>
      {:else if m.root}
        <rect x={noteX(m.fret) - 12} y={strY(m.str) - 12} width="24" height="24" rx="5" fill="var(--text)" />
        <text x={noteX(m.fret)} y={strY(m.str) + 4.5} text-anchor="middle" font-size="12" font-weight="700" fill="var(--bg)">{pc(m.str, m.fret)}</text>
      {:else}
        <circle cx={noteX(m.fret)} cy={strY(m.str)} r="12" fill="var(--text)" />
        <text x={noteX(m.fret)} y={strY(m.str) + 4.5} text-anchor="middle" font-size="12" font-weight="700" fill="var(--bg)">{pc(m.str, m.fret)}</text>
      {/if}
    {/each}
  {:else}
    {#each win.next as n, i}
      <g class:dim={dim(n)}>
        <circle cx={noteX(n.fret)} cy={strY(n.str)} r="13" fill="var(--bg)" stroke={color} stroke-width="2" />
        <text x={noteX(n.fret)} y={strY(n.str) + 4.5} text-anchor="middle" font-size="12" font-weight="600" fill={color}>{noteName(n.gp)}</text>
        <text x={noteX(n.fret) + 15} y={strY(n.str) - 11} font-size="11" fill="var(--muted)">{i + 1}</text>
      </g>
    {/each}
    {#each win.now as n}
      <g class:dim={dim(n)}>
        {#if !dim(n)}<circle cx={noteX(n.fret)} cy={strY(n.str)} r="24" fill={color} fill-opacity=".25" />{/if}
        <circle cx={noteX(n.fret)} cy={strY(n.str)} r="17" fill={color} stroke="var(--bg)" stroke-width="3" />
        <text x={noteX(n.fret)} y={strY(n.str) + 5} text-anchor="middle" font-size="14" font-weight="700" fill="var(--bg)">{noteName(n.gp)}</text>
      </g>
    {/each}
  {/if}
</svg>
<p class="legend">
  {#if layer === "akordi"}Hvat trenutnog akorda. Kvadrat je korijen, obrisi su isti tonovi akorda na ostatku vrata.
  {:else}Puni krug je {layer === "bas" ? "bas ton" : "ton"} koji sada svira. Obrisi s brojem su sljedeći tonovi, redom.{/if}
</p>

<style>
  .dim { opacity: 0.35; }
  svg { width: 100%; height: auto; display: block; }
  .legend { margin: 0; font-size: 14px; color: var(--muted); }
</style>
