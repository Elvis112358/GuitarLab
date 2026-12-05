<script lang="ts">
  // Koraci posla kao na platnu (trake napretka po koraku) i „Otkaži“.
  import type { Job } from "../lib/types";
  import { jobLabel, stepStates } from "../lib/library/view";

  let { job, oncancel }: { job: Job; oncancel: () => void } = $props();
  const active = $derived(job.state === "ceka" || job.state === "radi");
</script>

<div class="job" aria-live="polite">
  <ol aria-label="Koraci">
    {#each stepStates(job) as s}
      <li class={s.state}><span class="bar"></span><span class="lbl">{s.label}</span></li>
    {/each}
  </ol>
  <p class:err={job.state === "greska"}>{jobLabel(job)}</p>
  {#if active}
    <button class="btn" type="button" onclick={oncancel}>Otkaži</button>
  {/if}
</div>

<style>
  .job { flex: 1 1 100%; display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; padding-top: 14px; border-top: 1px solid var(--line); }
  ol { flex: 2 1 360px; margin: 0; padding: 0; list-style: none; display: grid; grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); gap: 8px; }
  li { display: flex; flex-direction: column; gap: 6px; font-size: 13px; color: var(--muted); }
  .bar { height: 6px; border-radius: 3px; background: var(--line); }
  li.gotovo .bar { background: var(--accent); }
  li.radi .bar { background: linear-gradient(90deg, var(--accent) 0 40%, var(--line) 40%); animation: pulse 1.4s ease-in-out infinite; }
  li.radi .lbl { color: var(--text); }
  @keyframes pulse { 50% { opacity: .55; } }
  p { margin: 0; flex: 1 1 200px; font-size: 14px; }
  p.err { color: var(--err); }
</style>
