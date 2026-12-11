<script lang="ts">
  // Nivo analize (samo admin): tri položaja, izbor jednim klikom; šta nivo radi i koliko traje je samo u tooltipu.
  import type { Nivo } from "../lib/types";
  import { NIVOI, oko } from "../lib/library/nivoi";

  let { nivo, procjene, onchange }: {
    nivo: Nivo; procjene: Record<Nivo, number | null>; onchange: (n: Nivo) => void;
  } = $props();
  const id = $props.id();
  let tip: Nivo | null = $state(null);
  const btns: HTMLButtonElement[] = $state([]);
  const shown = $derived(NIVOI.find((n) => n.id === tip));

  function key(e: KeyboardEvent, i: number) {
    if (e.key === "Escape" && tip) { e.stopPropagation(); tip = null; return; }
    const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const j = (i + d + NIVOI.length) % NIVOI.length;
    onchange(NIVOI[j].id);
    tip = NIVOI[j].id;
    btns[j]?.focus();
  }
</script>

<div class="wrap" role="presentation" onmouseleave={() => (tip = null)} onfocusout={() => (tip = null)}>
  <div class="seg" role="radiogroup" aria-label="Nivo analize">
    {#each NIVOI as n, i (n.id)}
      <button type="button" role="radio" aria-checked={n.id === nivo} tabindex={n.id === nivo ? 0 : -1}
        aria-describedby="nivo-tip-{id}" bind:this={btns[i]} onclick={() => { onchange(n.id); tip = n.id; }}
        onmouseenter={() => (tip = n.id)} onfocus={() => (tip = n.id)} onkeydown={(e) => key(e, i)}>
        <span class="lamp" aria-hidden="true"></span>{n.naziv}
      </button>
    {/each}
  </div>
  <span role="tooltip" id="nivo-tip-{id}" class="box" class:open={!!shown}>
    {#if shown}
      <b>{shown.naziv}{procjene[shown.id] !== null ? `, oko ${oko(procjene[shown.id])}` : ""}</b>
      <span>{shown.opis}</span>
    {/if}
  </span>
</div>

<style>
  .wrap { position: relative; display: inline-flex; }
  .seg { display: inline-flex; gap: 2px; padding: 3px; border: 1px solid var(--line); border-radius: 999px; background: var(--bg); }
  button { display: inline-flex; align-items: center; gap: 8px; min-height: 44px; padding: 0 16px; border: 0; border-radius: 999px;
    background: transparent; color: var(--text); font: 500 15px var(--f-body); cursor: pointer; }
  button[aria-checked="true"] { background: var(--text); color: var(--bg); font-weight: 600; }
  button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .lamp { width: 7px; height: 7px; border-radius: 50%; background: var(--line); }
  button[aria-checked="true"] .lamp { background: var(--accent); box-shadow: 0 0 8px var(--accent); }
  .box { display: none; position: absolute; z-index: 30; top: calc(100% + 10px); left: 50%; transform: translateX(-50%); width: 300px;
    padding: 10px 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); box-shadow: 0 10px 28px rgba(0, 0, 0, .45);
    font: 400 13px/1.45 var(--f-body); }
  .box.open { display: block; }
  b { display: block; font-weight: 600; font-size: 14px; }
  .box span { display: block; color: var(--muted); }
</style>
