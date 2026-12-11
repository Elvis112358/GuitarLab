<script lang="ts">
  // Izbor analize (admin, spec 2026-12-11-aktivna-analiza): u playeru aktivna, u editoru startna. Natpis „Analiza“
  // kao Tonalitet / Tempo u zaglavlju, ispod ime i meni sa sačuvanim analizama (strelice, Enter, Esc).
  import type { AnalizaInfo, Nivo } from "../lib/types";
  import { naziv, opisAnalize, sljedeci } from "../lib/player/analize";

  let { analize, aktivna, disabled = false, desno = true, onchange }: {
    analize: AnalizaInfo[]; aktivna: Nivo | null; disabled?: boolean; desno?: boolean; onchange: (n: Nivo) => void;
  } = $props(); // desno: meni poravnat uz desnu ivicu polja (zaglavlje playera je uz desni rub)

  let open = $state(false);
  let cur = $state(0); // opcija s fokusom tastature
  let root: HTMLElement | undefined = $state();
  const listId = `analize-${Math.random().toString(36).slice(2, 8)}`;
  const izabrana = $derived(aktivna ? naziv(aktivna) : "–");

  function toggle() {
    if (disabled) return;
    open = !open;
    if (open) {
      cur = Math.max(0, analize.findIndex((a) => a.nivo === aktivna));
      setTimeout(() => root?.querySelectorAll<HTMLElement>("[role=option]")[cur]?.focus());
    }
  }
  function pick(n: Nivo) {
    open = false;
    root?.querySelector<HTMLButtonElement>("button.sel")?.focus();
    if (n !== aktivna) onchange(n);
  }
  function onkey(e: KeyboardEvent) {
    if (!open) return;
    if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); open = false; root?.querySelector<HTMLButtonElement>("button.sel")?.focus(); }
    else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      cur = sljedeci(cur, e.key === "ArrowDown" ? 1 : -1, analize.length);
      root?.querySelectorAll<HTMLElement>("[role=option]")[cur]?.focus();
    } else if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(analize[cur].nivo); }
  }
</script>

<svelte:window onclick={(e) => { if (open && !root?.contains(e.target as Node)) open = false; }} />

<div class="izbor" bind:this={root} role="presentation" onkeydown={onkey}>
  <dt>Analiza</dt>
  <dd>
    {#if analize.length < 2}
      {izabrana}
    {:else}
      <button class="sel" type="button" aria-haspopup="listbox" aria-expanded={open} aria-controls={listId}
        {disabled} title={disabled ? "Sačekaj da analiza završi" : undefined} onclick={toggle}>
        {izabrana}<span class="icon" aria-hidden="true">{open ? "expand_less" : "expand_more"}</span>
      </button>
      {#if open}
        <div class="menu" class:desno id={listId} role="listbox" aria-label="Analiza">
          {#each analize as a, i (a.nivo)}
            <div class="opt" class:on={a.nivo === aktivna} role="option" aria-selected={a.nivo === aktivna}
              tabindex={i === cur ? 0 : -1} onclick={() => pick(a.nivo)} onkeydown={() => {}}>
              <span class="icon dot" class:lit={a.nivo === aktivna} aria-hidden="true">
                {a.nivo === aktivna ? "radio_button_checked" : "radio_button_unchecked"}</span>
              <span><b>{naziv(a.nivo)}</b>{#if opisAnalize(a, aktivna)}<span class="m">{opisAnalize(a, aktivna)}</span>{/if}</span>
            </div>
          {/each}
        </div>
      {/if}
    {/if}
  </dd>
</div>

<style>
  .izbor { position: relative; }
  dt { font-size: 13px; color: var(--muted); }
  dd { margin: 0; font-weight: 600; font-size: 17px; }
  .sel { all: unset; display: inline-flex; align-items: center; gap: 2px; min-height: 26px; cursor: pointer; border-radius: 6px; }
  .sel:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
  .sel:disabled { cursor: default; color: var(--muted); }
  .sel .icon { font-size: 20px; }
  .menu { position: absolute; top: calc(100% + 8px); left: -8px; z-index: 20; width: 280px; padding: 6px; border-radius: 10px;
    background: var(--panel); border: 1px solid var(--line); box-shadow: 0 12px 30px rgba(0, 0, 0, .5); }
  .menu.desno { left: auto; right: -8px; }
  .opt { display: flex; align-items: center; gap: 10px; min-height: 48px; padding: 6px 10px; border-radius: 8px; cursor: pointer; }
  .opt:hover, .opt:focus-visible { background: var(--panel-2, var(--line)); outline: none; }
  .opt.on { background: var(--panel-2, var(--line)); }
  .opt b { display: block; font-size: 15px; }
  .m { display: block; font-size: 13px; font-weight: 400; color: var(--muted); }
  .dot { color: var(--muted); font-size: 20px; }
  .dot.lit { color: var(--accent); }
</style>
