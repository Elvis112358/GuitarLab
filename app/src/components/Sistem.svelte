<script lang="ts">
  // Korisnička verzija: preuzimanje modela za analizu i nova verzija programa (desktop/sistem.py).
  import * as api from "../lib/api";
  import { loadInfo, sistem } from "../lib/info.svelte";
  import { modelsView, programView, sistemPoll } from "../lib/sistem";

  const models = $derived(modelsView(sistem.info));
  const program = $derived(programView(sistem.info));
  let error = $state("");
  let installing = $state(false);

  $effect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stop = false;
    const tick = async () => {
      await loadInfo();
      if (!stop) timer = setTimeout(tick, sistemPoll(sistem.info));
    };
    timer = setTimeout(tick, sistemPoll(sistem.info));
    return () => { stop = true; clearTimeout(timer); };
  });

  async function act(fn: () => Promise<unknown>) {
    try {
      await fn();
      error = "";
    } catch (e) {
      error = (e as Error).message;
    }
    await loadInfo();
  }

  const cancel = (id: string | undefined) => id && act(() => api.cancelJob(id));
  const install = () => act(async () => { await api.installProgram(); installing = true; });
  const pct = (x: number) => `${Math.round(x * 100)} %`;
</script>

{#if installing}
  <section class="panel sys" role="status">
    <span class="icon" aria-hidden="true">system_update</span>
    <div class="txt">
      <h2>Instalacija nove verzije je pokrenuta</h2>
      <p class="muted">Program se zatvara. Kad instalacija završi, ponovo otvori GuitarLab.</p>
    </div>
  </section>
{:else}
  {#if models.kind !== "nista"}
    <section class="panel sys" aria-label="Modeli za analizu">
      <span class="icon" aria-hidden="true">{models.kind === "greska" || models.kind === "offline" ? "cloud_off" : "download"}</span>
      <div class="txt">
        {#if models.kind === "prvi"}
          <h2>Preuzmi modele za analizu</h2>
          <p class="muted">Za razdvajanje traka i prepoznavanje akorada program jednom preuzme modele ({models.size}). Tvoje pjesme ostaju na ovom računaru.</p>
        {:else if models.kind === "preuzima"}
          <h2>Preuzimam modele… {pct(models.progress)}</h2>
          <div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(models.progress * 100)}>
            <span style:width={pct(models.progress)}></span>
          </div>
        {:else if models.kind === "greska"}
          <h2>Preuzimanje modela nije uspjelo</h2>
          <p class="muted">{models.message}</p>
        {:else if models.kind === "novi"}
          <h2>Novi modeli za analizu ({models.version})</h2>
          <p class="muted">Bolje prepoznavanje akorada. Preuzima se {models.size}; stare analize ostaju dok ne klikneš „Analiziraj“.</p>
        {:else if models.kind === "offline"}
          <h2>Modeli za analizu nisu preuzeti</h2>
          <p class="muted">Program trenutno ne može doći do servera s modelima. Provjeri internet vezu.</p>
        {/if}
      </div>
      <div class="act">
        {#if models.kind === "prvi" || models.kind === "novi"}
          <button class="btn pri" type="button" onclick={() => act(api.downloadModels)}>Preuzmi ({models.size})</button>
        {:else if models.kind === "preuzima"}
          <button class="btn" type="button" onclick={() => cancel(sistem.info?.modeli?.posao?.id)}>Otkaži</button>
        {:else if models.kind === "greska"}
          <button class="btn pri" type="button" onclick={() => act(api.downloadModels)}>Pokušaj ponovo</button>
        {:else}
          <button class="btn" type="button" onclick={() => act(() => loadInfo(true))}>Pokušaj ponovo</button>
        {/if}
      </div>
    </section>
  {/if}
  {#if program.kind !== "nista"}
    <section class="panel sys" aria-label="Nova verzija programa">
      <span class="icon" aria-hidden="true">system_update</span>
      <div class="txt">
        {#if program.kind === "preuzima"}
          <h2>Preuzimam verziju {program.version}… {pct(program.progress)}</h2>
          <div class="bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(program.progress * 100)}>
            <span style:width={pct(program.progress)}></span>
          </div>
        {:else if program.kind === "spremna"}
          <h2>Verzija {program.version} je spremna za instalaciju</h2>
          {#if program.notes}<p class="muted">{program.notes}</p>{/if}
        {:else if program.kind === "greska"}
          <h2>Preuzimanje verzije {program.version} nije uspjelo</h2>
          <p class="muted">{program.message}</p>
        {:else}
          <h2>Nova verzija programa: {program.version}</h2>
          {#if program.notes}<p class="muted">{program.notes}</p>{/if}
        {/if}
      </div>
      <div class="act">
        {#if program.kind === "nova" || program.kind === "greska"}
          <button class="btn" type="button" onclick={() => act(api.downloadProgram)}>Preuzmi ({program.size})</button>
        {:else if program.kind === "preuzima"}
          <button class="btn" type="button" onclick={() => cancel(sistem.info?.program?.posao?.id)}>Otkaži</button>
        {:else if program.kind === "spremna"}
          <button class="btn pri" type="button" onclick={install}>Instaliraj i zatvori program</button>
        {/if}
      </div>
    </section>
  {/if}
{/if}
{#if error}<p class="error" role="alert">{error}</p>{/if}

<style>
  .sys { display: flex; flex-wrap: wrap; align-items: center; gap: 12px 18px; padding: 16px 20px; margin-bottom: 16px; }
  .sys > .icon { font-size: 28px; color: var(--accent); }
  .txt { flex: 1 1 320px; min-width: 0; }
  h2 { margin: 0; font-size: 17px; font-weight: 600; }
  p { margin: 4px 0 0; }
  .bar { margin-top: 10px; height: 6px; border-radius: 3px; background: var(--line); overflow: hidden; }
  .bar span { display: block; height: 100%; background: var(--accent); transition: width .4s; }
  .act { display: flex; gap: 8px; }
  .error { color: var(--err); }
</style>
