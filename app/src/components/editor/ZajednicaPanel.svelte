<script lang="ts">
  // Prijedlozi iz zajednice (admin): razlike serverske verzije po taktu. Usvoji ide kroz rutu review/chord (isto kao
  // dupli klik na akord), ali akord ostaje nepotvrđen dok ga Elvis ne potvrdi; Odbij samo skriva prijedlog. Kad su svi riješeni, serverska revizija postaje osnova objave.
  import * as api from "../../lib/api";
  import { ApiError } from "../../lib/api";
  import { mmss } from "../../lib/player/format";
  import type { ReviewStore } from "../../lib/review/store.svelte";
  import type { PrijedlogTakta, PrijedloziZajednice } from "../../lib/zajednica";
  import type { ReviewData } from "../../lib/types";

  let { id, store, onlisten }: { id: string; store: ReviewStore; onlisten: (t: number) => void } = $props();

  let p = $state<PrijedloziZajednice | null>(null);
  let done = $state<Record<number, "usvojen" | "odbijen" | "rucno">>({});
  let busy = $state(false);
  let error = $state("");
  let finished = $state(false);
  let baseCount = 0;  // broj akorada trake kad su prijedlozi stigli: k važi dok se taj broj ne promijeni

  const realCount = () => (store.data?.chords ?? []).filter((c) => c.c !== "X").length;
  const open = $derived((p?.prijedlozi ?? []).map((x, i) => ({ x, i })).filter(({ i }) => !done[i]));
  const indexValid = $derived(store.data ? realCount() === baseCount : false);

  $effect(() => {
    api.prijedloziZajednice(id).then((r) => { p = r; baseCount = realCount(); }).catch((e) => {
      if (!(e instanceof ApiError && e.status === 404)) error = (e as Error).message;
    });
  });

  async function adopt(i: number, x: PrijedlogTakta) {
    busy = true; error = "";
    try {
      for (const ch of x.izmjene ?? []) store.apply(await store.post<ReviewData>("chord", { k: ch.k, label: ch.label, potvrdi: false }));
      done[i] = "usvojen";
      store.say(`Usvojeno: takt ${x.takt + 1} u „${x.naziv_dijela}“ je sad ${x.novi.join(" ")}${x.taktova > 1 ? ` (akord traje do takta ${x.takt + x.taktova})` : ""}. Akord je označen s ? dok ga ne potvrdiš. akordi.txt sačuvan; spremi nacrt.`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }

  async function finish() {
    busy = true; error = "";
    try {
      await api.osnovaZajednice(id);
      finished = true;
      store.say(`Izmjene zajednice pregledane; osnova za objavu je revizija ${p?.revizija}.`);
    } catch (e) {
      error = (e as Error).message;
    } finally {
      busy = false;
    }
  }
</script>

{#if p && !finished && (!p.struktura_ista || p.prijedlozi.length)}
  <section class="panel box" aria-label="Prijedlozi iz zajednice">
    <h2 class="label">Iz zajednice <span>{p.autor}, revizija {p.revizija}</span></h2>
    {#if !p.struktura_ista}
      <p class="muted">Na serveru je drugačiji broj dijelova ili taktova, pa se razlike ne mogu ponuditi po taktu. Uporedi ručno
        i izmijeni u Uredi tekst i akorde.</p>
      <label class="srv">Tekst sa servera
        <textarea readonly rows="12" value={p.tekst_servera ?? ""}></textarea>
      </label>
    {:else}
      <p class="muted">{open.length ? `${open.length} od ${p.prijedlozi.length} za odluku.` : "Sve je riješeno."}
        {#if !indexValid && open.length}Traka ima druge akorde nego kad su prijedlozi stigli: usvajaj ručno ili ponovo otvori editor.{/if}</p>
      <ol>
        {#each open.slice(0, 20) as { x, i } (i)}
          <li>
            <div class="what">
              <span class="muted">{x.naziv_dijela}, takt {x.takt + 1}{#if x.taktova > 1}–{x.takt + x.taktova}{/if} · {mmss(x.od_s)}</span>
              <span><s>{x.stari.join(" ") || "—"}</s> → <b>{x.novi.join(" ") || "—"}</b></span>
            </div>
            <div class="row">
              <button class="btn" type="button" onclick={() => onlisten(x.od_s)}>Poslušaj</button>
              {#if x.rucno || !indexValid}
                <span class="muted small">Ručno u Uredi tekst i akorde</span>
                <button class="btn" type="button" onclick={() => (done[i] = "rucno")}>Riješeno</button>
              {:else}
                <button class="btn pri" type="button" disabled={busy} onclick={() => adopt(i, x)}>Usvoji</button>
              {/if}
              <button class="btn" type="button" onclick={() => (done[i] = "odbijen")}>Odbij</button>
            </div>
          </li>
        {/each}
      </ol>
      {#if open.length > 20}<p class="muted">… i još {open.length - 20}</p>{/if}
    {/if}
    {#if !p.struktura_ista || !open.length}
      <button class="btn pri" type="button" disabled={busy} onclick={finish}
        title="Serverska revizija postaje osnova, pa sljedeća objava iz programa ne dobija 409">Završi pregled izmjena</button>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .box { padding: 14px 16px; display: flex; flex-direction: column; gap: 10px; }
  h2 span { font-weight: 400; text-transform: none; letter-spacing: 0; margin-left: 6px; }
  p { margin: 0; font-size: 14px; }
  ol { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 10px; }
  li { display: flex; flex-direction: column; gap: 6px; padding-bottom: 8px; border-bottom: 1px solid var(--line); }
  .what { display: flex; flex-direction: column; }
  s { color: var(--muted); }
  b { font-family: var(--f-head); font-size: 20px; color: var(--accent); }
  .row { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .small { font-size: 13px; }
  .srv { display: grid; gap: 4px; font-size: 13px; color: var(--muted); }
  textarea { width: 100%; font: 13px/1.4 var(--f-mono); background: var(--bg); color: var(--text); border: 1px solid var(--line);
    border-radius: 8px; padding: 8px; resize: vertical; }
  .error { color: var(--err); }
</style>
