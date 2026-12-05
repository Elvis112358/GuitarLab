<script lang="ts">
  // Dijagram hvata kao na platnu: 6 žica, 5 pragova, kvadrat je korijen, × ne svira, o prazna žica.
  import { rootStrings, shapeFor } from "../lib/player/shapes";
  let { label, width = 112 }: { label: string; width?: number } = $props();
  const shape = $derived(shapeFor(label));
  const roots = $derived(rootStrings(label));
  const X = [22, 41, 60, 79, 98, 117];
  const Y0 = 30, FRET = 22;
  const y = (f: number) => Y0 + (f - shape!.base + 0.5) * FRET;
</script>

{#if shape}
  <svg viewBox="0 0 130 150" style:width="{width}px" role="img" aria-label="hvat {label}">
    {#if shape.base === 1}<rect x="21" y="25" width="97" height="5" fill="currentColor" />
    {:else}<text x="8" y={Y0 + FRET / 2 + 4} text-anchor="middle" font-size="13" fill="currentColor">{shape.base}</text>{/if}
    {#each [0, 1, 2, 3, 4, 5] as i}
      <line x1="22" x2="117" y1={Y0 + i * FRET} y2={Y0 + i * FRET} stroke="currentColor" stroke-opacity=".4" />
    {/each}
    {#each X as sx}<line x1={sx} x2={sx} y1={Y0} y2={Y0 + 5 * FRET} stroke="currentColor" stroke-opacity=".75" />{/each}
    {#if shape.barre !== null}
      {@const strings = shape.frets.map((f, i) => (f === shape.barre ? i : -1)).filter((i) => i >= 0)}
      <rect x={X[strings[0]] - 7.5} y={y(shape.barre) - 7.5} width={X[strings[strings.length - 1]] - X[strings[0]] + 15}
        height="15" rx="7.5" fill="currentColor" opacity=".55" />
    {/if}
    {#each shape.frets as f, i}
      {#if f === null}<text x={X[i]} y="20" text-anchor="middle" font-size="13" fill="currentColor">×</text>
      {:else if f === 0}<circle cx={X[i]} cy="16" r="4.5" fill="none" stroke="currentColor" stroke-width="1.5" />
      {:else if roots[i]}<rect x={X[i] - 7.5} y={y(f) - 7.5} width="15" height="15" rx="3" fill="currentColor" />
      {:else}<circle cx={X[i]} cy={y(f)} r="7.5" fill="currentColor" />{/if}
    {/each}
  </svg>
{:else}
  <p class="none" style:width="{width}px">Nema dijagrama za {label}</p>
{/if}

<style>
  svg { display: block; max-width: 100%; height: auto; }
  .none { margin: 0; font-size: 13px; color: var(--muted); }
</style>
