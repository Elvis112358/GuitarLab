<script lang="ts">
  // Traka pregleda: dijelovi, akordi, dobe i glava reprodukcije (70 px po sekundi), kao u starom pregledu.
  import type { Chord } from "../../lib/types";
  import type { ReviewStore } from "../../lib/review/store.svelte";
  import { chordSections, snapped } from "../../lib/review/grid";
  import { boundaryIndex, isInstrumental, resizeEdge } from "../../lib/review/timeline";
  import { mmss } from "../../lib/player/format";

  let { store, time, playing, duration, onseek, onchord, onsection, onboundary }: {
    store: ReviewStore; time: number; playing: boolean; duration: number;
    onseek: (t: number) => void; onchord: (i: number) => void;
    onsection: (s: { sec: number; name: string }) => void; onboundary: (sec: number, k: number) => void;
  } = $props();

  const PX = 70;
  const data = $derived(store.data!);
  let preview: Chord[] | null = $state(null);
  let guide: number | null = $state(null);
  const chords = $derived(preview ?? data.chords);
  const sections = $derived(chordSections(chords, data.lines));
  const width = $derived((duration || data.chords[data.chords.length - 1]?.e || 0) * PX + 40);
  const now = $derived(chords.findIndex((c) => time >= c.s && time < c.e));

  let scroller: HTMLDivElement;
  let tl: HTMLDivElement;
  $effect(() => {
    const x = time * PX;
    if (playing && scroller && (x < scroller.scrollLeft + 80 || x > scroller.scrollLeft + scroller.clientWidth - 160)) scroller.scrollLeft = x - 160;
  });
  export function reveal(i: number) {
    const c = data.chords[i];
    if (c && scroller) scroller.scrollLeft = c.s * PX - scroller.clientWidth / 2;
  }

  const xToT = (clientX: number) => (clientX - tl.getBoundingClientRect().left) / PX;
  let justDragged = false;

  function startEdge(e: PointerEvent, i: number, edge: "start" | "end") {
    e.preventDefault(); e.stopPropagation();
    const h = e.currentTarget as HTMLElement;
    h.setPointerCapture(e.pointerId);
    const snap = $state.snapshot(data.chords) as Chord[];
    const move = (ev: PointerEvent) => {
      const raw = xToT(ev.clientX);
      const t = ev.altKey ? raw : snapped(data.beat_grid, raw);
      const copy = structuredClone(snap);
      if (!resizeEdge(copy, i, edge, t, ev.shiftKey)) return;
      preview = copy;
      store.say(`${copy[i].c}: ${copy[i].s.toFixed(2)}–${copy[i].e.toFixed(2)} s`);
    };
    h.addEventListener("pointermove", move);
    h.addEventListener("pointerup", () => {
      h.removeEventListener("pointermove", move);
      if (preview) {
        data.chords = preview;
        data.chords[i].confirmed = true;
        store.selected = i;
        store.touch();
        const c = data.chords[i];
        onseek(Math.max(0, (edge === "start" ? c.s : c.e) - 1));
        justDragged = true;
        setTimeout(() => (justDragged = false), 0);
      }
      preview = null;
    }, { once: true });
  }

  function startSecEdge(e: PointerEvent, secB: number) {
    e.preventDefault(); e.stopPropagation();
    const h = e.currentTarget as HTMLElement;
    h.setPointerCapture(e.pointerId);
    let k = -1;
    const move = (ev: PointerEvent) => {
      k = boundaryIndex(data.chords, xToT(ev.clientX));
      const c = data.chords.filter((c) => c.c !== "X")[k];
      guide = c.s;
      store.say(`Granica dijela na ${c.c} (${mmss(c.s)})`);
    };
    h.addEventListener("pointermove", move);
    h.addEventListener("pointerup", () => {
      h.removeEventListener("pointermove", move);
      guide = null;
      if (k >= 0) onboundary(secB, k);
    }, { once: true });
  }

  function click(i: number) {
    if (justDragged) return;
    store.selected = i;
    onseek(data.chords[i].s);
  }
</script>

<div class="scroller" bind:this={scroller}>
  <div class="tl" bind:this={tl} style:width="{width}px">
    {#each sections as s, j (s.sec + ":" + s.s)}
      {@const solo = isInstrumental(s.name)}
      {@const sug = !solo && store.vocal.includes(s.sec)}
      <!-- svelte-ignore a11y_no_static_element_interactions -->
      <div class="sec" class:solo class:sug style:left="{s.s * PX}px" style:width="{Math.max(2, (s.e - s.s) * PX - 2)}px"
        title={(solo ? "Instrumentalni dio: nema stihova. " : sug ? "Model u ovom dijelu skoro ne čuje pjevanje: možda je solo. " : "")
          + "Dupli klik: označi kao solo ili skini oznaku. Povuci ivicu: promijeni dužinu dijela."}
        ondblclick={() => onsection(s)}>
        {s.name}{sug ? " · bez vokala?" : ""}
        {#if sections[j - 1]?.sec === s.sec - 1}
          <span class="sedge l" title="Povuci: pomjeri granicu između dva dijela (lijepi se za početak akorda)"
            onpointerdown={(e) => startSecEdge(e, s.sec)} ondblclick={(e) => e.stopPropagation()}></span>
        {/if}
        {#if sections[j + 1]?.sec === s.sec + 1}
          <span class="sedge r" title="Povuci: pomjeri granicu između dva dijela (lijepi se za početak akorda)"
            onpointerdown={(e) => startSecEdge(e, s.sec + 1)} ondblclick={(e) => e.stopPropagation()}></span>
        {/if}
      </div>
    {/each}
    {#each chords as c, i (i)}
      <!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_static_element_interactions -->
      <div class="ch" class:x={c.c === "X"} class:flag={c.flag && !c.confirmed} class:done={c.confirmed}
        class:sel={i === store.selected} class:now={i === now} class:resizing={preview !== null && i === store.selected}
        style:left="{c.s * PX}px" style:width="{Math.max(4, (c.e - c.s) * PX - 2)}px"
        title={c.c === "X" ? "Dio snimka koji tekst ne bilježi (ne ocjenjuje se)" : `${c.c} od ${c.s.toFixed(2)} s`}
        onclick={() => click(i)} ondblclick={() => onchord(i)}>
        <div class="n">{c.c === "X" ? "van teksta" : c.c}</div>
        <div class="m">{mmss(c.s)}</div>
        <span class="edge l" title="Povuci: pomjeri početak (Shift gura susjede)" onpointerdown={(e) => startEdge(e, i, "start")}></span>
        <span class="edge r" title="Povuci: pomjeri kraj (Shift gura susjede)" onpointerdown={(e) => startEdge(e, i, "end")}></span>
      </div>
    {/each}
    {#each data.beat_grid as b}<div class="beat" style:left="{b * PX}px"></div>{/each}
    <div class="ph" style:left="{time * PX}px"></div>
    {#if guide !== null}<div class="guide" style:left="{guide * PX}px"></div>{/if}
  </div>
</div>

<style>
  .scroller { overflow-x: auto; padding: 12px 0 4px; scrollbar-color: var(--line) var(--bg); }
  .tl { position: relative; height: 150px; }
  .sec, .ch { position: absolute; overflow: hidden; white-space: nowrap; border-radius: 6px; }
  .sec { top: 0; height: 26px; padding: 3px 8px; font-size: 12px; background: var(--panel); border: 1px solid var(--line); color: var(--muted); cursor: pointer; user-select: none; }
  .sec.solo { background: transparent; border-style: dotted; color: var(--text); }
  .sec.solo::before { content: "♪ "; }
  .sec.sug { border: 2px dashed var(--muted); }
  .sedge, .edge { position: absolute; top: 0; bottom: 0; width: 9px; cursor: ew-resize; z-index: 2; }
  .sedge.l, .edge.l { left: 0; }
  .sedge.r, .edge.r { right: 0; }
  .sedge:hover, .edge:hover { background: rgba(79, 195, 217, .45); }
  .guide { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--bass); pointer-events: none; }
  .ch { top: 34px; height: 64px; padding: 6px 8px; border: 1px solid var(--line); background: var(--panel); cursor: pointer; user-select: none; }
  .n { font-family: var(--f-head); font-weight: 800; font-size: 28px; line-height: 1; }
  .m { font-size: 11px; color: var(--muted); }
  .ch.x { background: transparent; border-style: dotted; color: var(--muted); }
  .ch.flag { border: 2px dashed var(--muted); }
  .ch.flag .n::after { content: " ?"; color: var(--muted); }
  .ch.done .m::before { content: "✓ "; color: var(--ok); }
  .ch.now { background: #2a2016; border-color: var(--accent); }
  .ch.sel { outline: 3px solid var(--bass); outline-offset: -3px; }
  .ch.resizing { outline: 2px solid var(--bass); outline-offset: -2px; }
  .beat { position: absolute; top: 104px; width: 1px; height: 10px; background: var(--line); }
  .ph { position: absolute; top: 0; bottom: 0; width: 2px; background: var(--accent); pointer-events: none; }
</style>
