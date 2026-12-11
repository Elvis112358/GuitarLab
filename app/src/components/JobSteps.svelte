<script lang="ts">
  // Posao po fazama (spec nivoi analize): traka po fazi, jedan red s fazom, pod-korakom, „još oko N min“ i „Otkaži“.
  import type { Job } from "../lib/types";
  import { fazeView, jobLabel } from "../lib/library/view";
  import Tip from "./Tip.svelte";

  let { job, oncancel, onretry }: { job: Job; oncancel: () => void; onretry?: () => void } = $props();
  const active = $derived(job.state === "ceka" || job.state === "radi");
  let now = $state(Date.now() / 1000);
  $effect(() => {
    if (!active) return;
    const t = setInterval(() => (now = Date.now() / 1000), 1000);
    return () => clearInterval(t);
  });
  const v = $derived(fazeView(job, now));
</script>

<div class="job" aria-live="polite">
  <ol aria-label="Faze">
    {#each v.faze as f (f.id)}
      <li class={f.stanje}>
        <span class="bar"><span class="fill" class:puls={f.puls} style="width: {f.puls ? 40 : Math.round(f.fill * 100)}%"></span></span>
        <span class="lbl">{f.naziv}</span>
      </li>
    {/each}
  </ol>
  <div class="row">
    {#if job.state === "greska"}
      <p class="err">{jobLabel(job)}</p>
      {#if onretry}<button class="btn" type="button" onclick={onretry}>Pokušaj ponovo</button>{/if}
    {:else}
      <div class="now">
        {#if v.tekuca}
          <p><b>{v.tekuca.naziv}</b>{#if v.tekuca.pod}<span class="muted">: {v.tekuca.pod}</span>{/if}</p>
          {#if v.tekuca.opis}<Tip label={v.tekuca.naziv} text={v.tekuca.opis} />{/if}
        {:else}<p>{jobLabel(job)}</p>{/if}
      </div>
      <div class="end">
        {#if v.ostalo}<span class="muted">{v.ostalo}</span>{/if}
        {#if active}<button class="btn" type="button" onclick={oncancel}>Otkaži</button>{/if}
      </div>
    {/if}
  </div>
</div>

<style>
  .job { flex: 1 1 100%; display: flex; flex-direction: column; gap: 10px; padding-top: 14px; border-top: 1px solid var(--line); }
  ol { margin: 0; padding: 0; list-style: none; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
  li { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--muted); }
  .bar { height: 6px; border-radius: 3px; background: var(--line); overflow: hidden; }
  .fill { display: block; height: 100%; background: var(--accent); transition: width 1s linear; }
  .fill.puls { animation: pulse 1.4s ease-in-out infinite; }
  li.radi .lbl { color: var(--text); }
  li.greska .fill { background: var(--err); }
  @keyframes pulse { 50% { opacity: .55; } }
  @media (prefers-reduced-motion: reduce) { .fill.puls { animation: none; } .fill { transition: none; } }
  .row { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px 16px; }
  .now { display: flex; align-items: center; gap: 4px; }
  .end { display: flex; align-items: center; gap: 14px; font-size: 14px; }
  p { margin: 0; font-size: 15px; }
  b { font-weight: 600; }
  .err { color: var(--err); flex: 1 1 200px; }
</style>
