<script lang="ts">
  // Iz zajednice (samo admin): javne verzije i ispravke sa servera. Uvoz pravi training/<pjesma>/akordi.txt i izvor.json;
  // u ground_truth ulazi tek kad Elvis pjesmu pregleda i potvrdi. Audio se ne preuzima: mp3 po YouTube linku dodaje Elvis.
  import * as api from "../lib/api";
  import { href } from "../lib/router";
  import { filterItems, stanjeLabel, type FilterZajednice, type StavkaZajednice } from "../lib/zajednica";

  let stavke = $state<StavkaZajednice[]>([]);
  let prijavljen = $state(false);
  let loaded = $state(false);
  let busy = $state(false);
  let error = $state("");
  let notice = $state("");
  let filter = $state<FilterZajednice>({ trusted: false, minGlasova: 0, samoMoje: false, samoIspravke: false,
    stanja: ["novo", "izmijenjeno", "uvezeno"] });
  let prikaziOdbacene = $state(false);
  const shown = $derived(filterItems(stavke, { ...filter, stanja: prikaziOdbacene ? [] : filter.stanja }));

  async function load() {
    try {
      const r = await api.zajednica();
      stavke = r.stavke; prijavljen = r.prijavljen; error = "";
    } catch (e) {
      error = (e as Error).message;
    }
    loaded = true;
  }
  $effect(() => { load(); });

  async function act(fn: () => Promise<string | void>) {
    busy = true; error = ""; notice = "";
    try {
      notice = (await fn()) ?? "";
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
      await load();
    }
  }

  const pull = () => act(async () => {
    const r = await api.povuci();
    return r.nove ? `Stiglo ${r.nove} verzija (ukupno ${r.ukupno}).` : "Nema ništa novo.";
  });
  const importIt = (s: StavkaZajednice) => act(async () => {
    const r = await api.uvezi(s.version_id);
    return `Uvezeno u ${r.folder}. Dodaj mp3 snimka po YouTube linku u taj folder, pa pjesmu pregledaj kao ostale.`;
  });
  const dismissIt = (s: StavkaZajednice) => act(async () => { await api.odbaci(s.version_id); });
</script>

<div class="top">
  <div>
    <h1>Iz zajednice</h1>
    <p class="muted">Javne verzije i ispravke korisnika. Ništa ne ulazi u učenje modela dok pjesmu ne pregledaš i potvrdiš.</p>
  </div>
  <button class="btn pri" type="button" disabled={busy || !prijavljen} onclick={pull}>
    <span class="icon" aria-hidden="true">cloud_download</span>{busy ? "Radim…" : "Povuci"}
  </button>
</div>

{#if loaded && !prijavljen}<p class="muted">Poveži nalog (gore desno) da bi povukao izmjene sa servera.</p>{/if}

<fieldset class="filters panel">
  <legend class="sr">Filteri</legend>
  <label><input type="checkbox" bind:checked={filter.trusted} /> Samo TRUSTED</label>
  <label>Najmanje glasova <input type="number" min="0" max="999" bind:value={filter.minGlasova} /></label>
  <label><input type="checkbox" bind:checked={filter.samoMoje} /> Samo pjesme koje imam</label>
  <label><input type="checkbox" bind:checked={filter.samoIspravke} /> Samo s ispravkama (otisak)</label>
  <label><input type="checkbox" bind:checked={prikaziOdbacene} /> Prikaži i odbačene</label>
</fieldset>

{#if notice}<p class="notice" role="status">{notice}</p>{/if}
{#if error}<p class="error" role="alert">{error}</p>{/if}

{#if shown.length}
  <div class="wrap">
    <table>
      <thead>
        <tr><th>Pjesma</th><th>Vlasnik</th><th>Glasova</th><th>Snimak</th><th>Stanje</th><th><span class="sr">Akcije</span></th></tr>
      </thead>
      <tbody>
        {#each shown as s (s.version_id)}
          <tr>
            <td><strong>{s.naziv}</strong><br /><span class="muted">{s.izvodjac} · revizija {s.revizija}</span></td>
            <td>{s.vlasnik.ime}{#if s.vlasnik.trusted} <span class="tag">TRUSTED</span>{/if}</td>
            <td>{s.glasova}{#if s.ispravki}<br /><span class="muted small">ispravki: {s.ispravki}</span>{/if}</td>
            <td>{#if s.youtube}<a href={s.youtube} target="_blank" rel="noopener noreferrer">{s.youtube_naslov || s.youtube}</a>{/if}</td>
            <td><span class="state {s.stanje}">{stanjeLabel(s.stanje)}</span></td>
            <td class="actions">
              {#if s.stanje === "novo"}
                <button class="btn" type="button" disabled={busy} onclick={() => importIt(s)}>Uvezi</button>
              {:else if s.song_id_lokalno && !s.audio}
                <span class="muted small">Čeka mp3 u folderu pjesme</span>
              {:else if s.stanje === "izmijenjeno" && s.song_id_lokalno}
                <a class="btn" href={href({ name: "editor", id: s.song_id_lokalno })}>Pregledaj izmjene</a>
              {:else if s.song_id_lokalno}
                <a class="btn" href={href({ name: "player", id: s.song_id_lokalno })}>Otvori</a>
              {/if}
              {#if s.stanje !== "odbaceno"}
                <button class="btn" type="button" disabled={busy} onclick={() => dismissIt(s)}>Odbaci</button>
              {/if}
            </td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{:else if loaded}
  <p class="muted">{stavke.length ? "Nijedna verzija ne odgovara filterima." : "Još ništa nije povučeno. Klikni Povuci."}</p>
{/if}

<style>
  .top { display: flex; flex-wrap: wrap; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 20px; }
  h1 { margin: 0; font-family: var(--f-head); font-weight: 700; font-size: 48px; line-height: 1; }
  .top p { margin: 6px 0 0; }
  .filters { display: flex; flex-wrap: wrap; gap: 8px 20px; padding: 10px 16px; margin: 0 0 16px; }
  .filters label { display: inline-flex; align-items: center; gap: 8px; min-height: 40px; }
  .filters input[type="number"] { width: 64px; min-height: 36px; padding: 0 8px; border-radius: 6px; border: 1px solid var(--line);
    background: var(--bg); color: var(--text); font: inherit; }
  .wrap { overflow-x: auto; }
  table { width: 100%; border-collapse: collapse; }
  th { text-align: left; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: .14em; color: var(--muted);
    padding: 8px 10px; border-bottom: 1px solid var(--line); }
  td { padding: 10px; border-bottom: 1px solid var(--line); vertical-align: top; }
  .actions { display: flex; gap: 8px; flex-wrap: wrap; justify-content: flex-end; }
  .tag { font-size: 11px; font-weight: 700; letter-spacing: .1em; color: var(--bass); border: 1px solid var(--bass);
    border-radius: 4px; padding: 0 4px; }
  .state { font-weight: 600; }
  .state.izmijenjeno { color: var(--accent); }
  .state.odbaceno { color: var(--muted); }
  .small { font-size: 13px; }
  .notice { color: var(--ok); }
  .error { color: var(--err); }
  .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
</style>
