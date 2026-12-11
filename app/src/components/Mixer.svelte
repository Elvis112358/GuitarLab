<script lang="ts">
  import { gains, preset, save, setVolume, type MixState, type Preset, type Track } from "../lib/audio/mixer";

  // names / colors: nazivi i boje gitarskih traka iz izvora gitara (npr. stereo: „Ritam gitara (lijevo)“)
  let { id, tracks, mix = $bindable(), onchange, names = {}, colors = {} }: {
    id: string; tracks: Track[]; mix: MixState; onchange: (g: Record<string, number>) => void;
    names?: Record<string, string>; colors?: Record<string, string>;
  } = $props();

  const BASE: Record<string, string> = { guitar: "Gitara", guitar_a: "Gitara lijevo", guitar_b: "Gitara desno", vocals: "Vokal", vocals_lead: "Glavni vokal", vocals_back: "Prateći vokal",
    bass: "Bas", drums: "Bubnjevi", piano: "Klavir", other: "Ostalo" };
  const NAMES = $derived({ ...BASE, ...names });
  const COLOR = $derived<Record<string, string>>({ guitar: "var(--accent)", bass: "var(--bass)", ...colors });

  function apply(m: MixState) {
    mix = m;
    save(id, m);
    onchange(gains(m, tracks));
  }
  function toggle(kind: "solo" | "mute", t: Track) {
    const set = new Set(mix[kind]);
    if (set.has(t)) set.delete(t); else set.add(t);
    apply({ ...mix, [kind]: set, preset: null });
  }
  const PRESETS: [Preset, string][] = [["sve", "Sve"], ["karaoke", "Karaoke"], ["backing", "Backing track"]];
</script>

<section aria-label="Trake" class="mixer">
  <h2 class="label">Trake</h2>
  <div class="presets" role="group" aria-label="Brzi izbor">
    {#each PRESETS as [p, label]}
      <button type="button" class="btn" aria-pressed={mix.preset === p} onclick={() => apply(preset(p, tracks))}>{label}</button>
    {/each}
  </div>
  {#each tracks as t}
    <div class="row">
      <span class="dot" style:background={COLOR[t] ?? "var(--muted)"}></span>
      <label for="v-{t}">{NAMES[t] ?? t}</label>
      <input id="v-{t}" type="range" min="0" max="100" value={Math.round((mix.volume[t] ?? 1) * 100)}
        style:accent-color={COLOR[t] ?? "var(--muted)"}
        oninput={(e) => apply(setVolume(mix, t, +e.currentTarget.value / 100))} />
      <button type="button" class="sm" aria-pressed={mix.solo.has(t)} onclick={() => toggle("solo", t)}>Solo</button>
      <button type="button" class="sm" aria-pressed={mix.mute.has(t)} aria-label="Utišaj {NAMES[t] ?? t}" onclick={() => toggle("mute", t)}>
        <span class="icon">{mix.mute.has(t) ? "volume_off" : "volume_up"}</span></button>
    </div>
  {/each}
</section>

<style>
  .mixer { flex: 1 1 320px; min-width: 0; padding: 14px 16px; border-radius: 10px; background: var(--panel); display: flex; flex-direction: column; gap: 8px; }
  .presets { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 4px; }
  .presets .btn[aria-pressed="true"] { border-color: var(--text); background: var(--panel-2); }
  .row { display: flex; align-items: center; gap: 10px; }
  .dot { width: 10px; height: 10px; border-radius: 50%; flex: none; }
  label { width: 72px; font-size: 14px; }
  label:has(+ input) { min-width: 72px; width: auto; max-width: 160px; }
  input { flex: 1 1 auto; min-width: 60px; }
  .sm { min-width: 44px; height: 32px; border-radius: 6px; border: 1px solid var(--line); background: transparent; font: 600 13px var(--f-body); cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
  .sm[aria-pressed="true"] { background: var(--text); color: var(--bg); }
  .sm .icon { font-size: 18px; }
</style>
