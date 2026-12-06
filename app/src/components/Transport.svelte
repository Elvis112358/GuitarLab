<script lang="ts">
  import { mmss } from "../lib/player/format";
  let { playing, time, duration, rate, loopA, loopB, disabled = false, ontoggle, onseek, onrate, onloop, onfocus }: {
    playing: boolean; time: number; duration: number; rate: number; loopA: number | null; loopB: number | null; disabled?: boolean;
    ontoggle: () => void; onseek: (t: number) => void; onrate: (r: 0.5 | 0.75 | 1) => void; onloop: () => void; onfocus?: () => void;
  } = $props();
  const pct = (t: number) => (duration ? (100 * t) / duration : 0);
  let bar: HTMLDivElement;
  function seekAt(e: MouseEvent) {
    const r = bar.getBoundingClientRect();
    onseek(((e.clientX - r.left) / r.width) * duration);
  }
  function key(e: KeyboardEvent) {
    if (e.key === "ArrowLeft") onseek(time - 5);
    else if (e.key === "ArrowRight") onseek(time + 5);
    else return;
    e.preventDefault();
  }
  const loopLabel = $derived(loopA === null ? "Petlja A–B" : loopB === null ? "Postavi B" : "Petlja A–B");
</script>

<section aria-label="Reprodukcija" class="transport">
  <button type="button" class="play" aria-label={playing ? "Pauza" : "Sviraj"} onclick={ontoggle} {disabled}>
    <span class="icon fill">{playing ? "pause" : "play_arrow"}</span>
  </button>
  {#if onfocus}
    <button type="button" class="btn focus" data-fokus onclick={onfocus} {disabled}><span class="icon" aria-hidden="true">fullscreen</span>Fokus</button>
  {/if}
  <span class="time">{mmss(time)} <span class="muted">/ {mmss(duration)}</span></span>
  <div class="bar" bind:this={bar} role="slider" tabindex="0" aria-label="Položaj u pjesmi" aria-valuemin="0"
    aria-valuemax={Math.round(duration)} aria-valuenow={Math.round(time)} aria-valuetext={mmss(time)}
    onclick={seekAt} onkeydown={key}>
    <div class="fill" style:width="{pct(time)}%"></div>
    {#if loopA !== null}
      <div class="loop" style:left="{pct(loopA)}%" style:width="{loopB === null ? 0.4 : pct(loopB - loopA)}%" title="A–B petlja"></div>
    {/if}
  </div>
  <div class="tools">
    <label class="muted">Brzina
      <select value={String(rate)} onchange={(e) => onrate(+e.currentTarget.value as 0.5 | 0.75 | 1)}>
        <option value="0.5">50%</option><option value="0.75">75%</option><option value="1">100%</option>
      </select>
    </label>
    <button type="button" class="btn" aria-pressed={loopB !== null} class:on={loopA !== null} onclick={onloop}
      title="Prvi klik: početak (A), drugi: kraj (B), treći: isključi">
      {loopLabel}{#if loopA !== null}<span class="muted">{mmss(loopA)}–{loopB === null ? "…" : mmss(loopB)}</span>{/if}
    </button>
  </div>
</section>

<style>
  .transport { display: flex; flex-wrap: wrap; align-items: center; gap: 14px 20px; padding: 14px 18px; background: var(--panel); border-radius: 10px; }
  .play { width: 56px; height: 56px; border-radius: 50%; border: none; background: var(--accent); color: var(--bg); display: inline-flex; align-items: center; justify-content: center; cursor: pointer; }
  .play:disabled { opacity: .4; cursor: default; }
  .play .icon { font-size: 28px; }
  .fill.icon, .icon.fill { font-variation-settings: "FILL" 1; }
  .time { font-variant-numeric: tabular-nums; font-weight: 600; font-size: 17px; }
  .time .muted { font-weight: 400; }
  .bar { flex: 1 1 280px; min-width: 0; position: relative; height: 8px; border-radius: 4px; background: var(--line); cursor: pointer; }
  .bar > .fill { position: absolute; left: 0; top: 0; bottom: 0; border-radius: 4px; background: var(--accent); }
  .loop { position: absolute; top: -6px; bottom: -6px; border: 2px solid var(--text); border-radius: 4px; pointer-events: none; }
  .tools { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
  label { display: flex; align-items: center; gap: 8px; font-size: 13px; }
  select { min-height: 44px; padding: 0 10px; border-radius: 8px; border: 1px solid var(--line); background: var(--bg); color: var(--text); font: 500 15px var(--f-body); }
  .btn { min-height: 44px; }
  .btn.on { border-color: var(--text); }
  .btn.focus { display: inline-flex; align-items: center; gap: 8px; }
</style>
