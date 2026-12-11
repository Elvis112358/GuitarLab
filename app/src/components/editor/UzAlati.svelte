<script lang="ts">
  // Traka alata za tekst u pogledu „Uz pjesmu“ (plan 2B, spec 2026-12-09 tačka 5b): Poravnaj s vokalom,
  // Uvezi .lrc, Kucaj uz pjesmu i Zalijepi tekst (samo nacrt bez stihova, npr. iz GP-a). Rute tekst/* u desktop/review.py.
  import type { ReviewStore, Summary } from "../../lib/review/store.svelte";
  import type { PlayerData, ReviewData } from "../../lib/types";
  import { runJob } from "../../lib/review/posao";
  import { wordCounts } from "../../lib/review/uzpjesmu";
  import Tip from "../Tip.svelte";

  let { store, onkucaj }: { store: ReviewStore; onkucaj: () => void } = $props();

  type Words = Pick<PlayerData, "words" | "words_notice"> & { words_vokal?: ReviewData["words_vokal"] };

  const data = $derived(store.data!);
  const hasLyrics = $derived(data.lines.some((sec) => sec.lines.some((l) => l.lyric && l.lyric.trim())));
  const hasTimes = $derived(wordCounts(data.words).vrijeme > 0);
  let busy = $state("");
  let pasting = $state(false);
  let pasted = $state("");
  let file: HTMLInputElement | undefined = $state();

  function setWords(r: Words) {
    data.words = r.words;
    data.words_notice = r.words_notice;
    data.words_vokal = r.words_vokal ?? null;
  }

  /** Poravnanje s vokalom (posao „rijeci“, Whisper u .venv-tekst); tekst.txt se prvo uskladi sa stihovima. */
  async function align(): Promise<boolean> {
    busy = "Vremena riječi…";
    try {
      await store.post<Words>("tekst/pripremi");
      await runJob(store.id, "rijeci", (l) => (busy = l));
      return true;
    } catch (e) {
      store.say(`Poravnanje nije uspjelo: ${(e as Error).message}`, "err");
      return false;
    } finally {
      busy = "";
    }
  }

  async function alignWithVocal() {
    if (!(await align())) return;
    try {
      setWords(await store.post<Words>("tekst/pripremi"));
      const n = wordCounts(data.words);
      const traka = data.words_vokal === "glavni" ? " (glavni vokal)" : "";
      store.say(`${n.vrijeme} riječi ima vrijeme${traka}, ${n.provjeri} za provjeru (tačkasto podvučene).`);
    } catch (e) {
      store.say((e as Error).message, "err");
    }
  }

  async function importLrc(e: Event) {
    const input = e.currentTarget as HTMLInputElement;
    const f = input.files?.[0];
    input.value = "";
    if (!f) return;
    if (hasTimes && !confirm("Uvoz .lrc zamjenjuje sva vremena riječi ove pjesme (i ručno pomjerena). Prethodna vremena ostaju u arhivi. Nastaviti?")) return;
    busy = "Uvozim .lrc…";
    try {
      const r = await store.post<Words & { lrc: { poklopljeno: number; stihova: number } }>("tekst/lrc", { text: await f.text() });
      setWords(r);
      store.say(`Poklopljeno ${r.lrc.poklopljeno} od ${r.lrc.stihova} stihova; riječi u stihu su procjena (Iz kucanja).`);
    } catch (err) {
      store.say((err as Error).message, "err");
    } finally {
      busy = "";
    }
  }

  async function paste() {
    if (!pasted.trim()) return;
    busy = "Spremam tekst…";
    try {
      const r = await store.post<(ReviewData & { summary?: Summary }) | { tekst: "ceka_poravnanje" }>("tekst/zalijepi", { text: pasted });
      if ("tekst" in r && r.tekst === "ceka_poravnanje") {
        if (!(await align())) return;
        busy = "Stavljam akorde iznad riječi…";
        store.apply(await store.post<ReviewData & { summary?: Summary }>("tekst/akordi"));
      } else store.apply(r as ReviewData & { summary?: Summary });
      pasting = false;
      pasted = "";
      store.say("Tekst je u pjesmi, akordi nacrta su iznad riječi koja se pjeva. akordi.txt sačuvan. Provjeri pa Spremi nacrt.");
    } catch (e) {
      store.say((e as Error).message, "err");
    } finally {
      busy = "";
    }
  }
</script>

<div class="alati" role="toolbar" aria-label="Alati za tekst">
  {#if hasLyrics}
    <button type="button" class="btn" disabled={!!busy} onclick={alignWithVocal}><span class="icon" aria-hidden="true">graphic_eq</span>Poravnaj s vokalom</button>
    <Tip label="Poravnaj s vokalom" text="Program sluša vokalnu traku (glavni vokal kad je izdvojen) i svakoj riječi da početak i kraj. Ručno pomjerene riječi ostaju. Traje nekoliko minuta." />
    <button type="button" class="btn" disabled={!!busy} onclick={() => file?.click()}><span class="icon" aria-hidden="true">upload_file</span>Uvezi .lrc</button>
    <Tip label="Uvezi .lrc" text=".lrc ima vrijeme početka svakog stiha. Stihovi se poklope s tekstom pjesme; riječi u stihu se procjenjuju." />
    <button type="button" class="btn" disabled={!!busy} onclick={onkucaj}><span class="icon" aria-hidden="true">keyboard</span>Kucaj uz pjesmu</button>
    <Tip label="Kucaj uz pjesmu" text="Pjesma svira, a ti razmaknicom označiš početak svakog akorda (ili stiha). Privuče se na najbližu dobu." />
  {:else}
    <button type="button" class="btn pri" disabled={!!busy} onclick={() => (pasting = !pasting)}><span class="icon" aria-hidden="true">content_paste</span>Zalijepi tekst</button>
    <Tip label="Zalijepi tekst" text="Pjesma ima akorde, ali nema teksta. Zalijepi tekst (ili .lrc): program poravna riječi s vokalom i stavi akorde iznad riječi koja se pjeva." />
  {/if}
  <input type="file" accept=".lrc,.txt" hidden bind:this={file} onchange={importLrc} />
  {#if busy}<span class="muted" role="status">{busy}</span>{/if}
</div>

{#if pasting && !hasLyrics}
  <div class="paste panel">
    <label class="label" for="uz-paste">Tekst pjesme</label>
    <textarea id="uz-paste" rows="10" bind:value={pasted} placeholder={"[Strofa 1]\nPrvi stih…\n\nili sadržaj .lrc fajla"}></textarea>
    <div class="row">
      <button type="button" class="btn pri" disabled={!!busy || !pasted.trim()} onclick={paste}>Poravnaj s vokalom</button>
      <button type="button" class="btn" disabled={!!busy} onclick={() => (pasting = false)}>Odustani</button>
    </div>
  </div>
{/if}

<style>
  .alati { display: flex; flex-wrap: wrap; align-items: center; gap: 6px 8px; margin-bottom: 10px; }
  .btn { min-height: 40px; display: inline-flex; align-items: center; gap: 6px; }
  .btn .icon { font-size: 20px; }
  .paste { display: flex; flex-direction: column; gap: 8px; padding: 14px 16px; margin-bottom: 12px; }
  .paste textarea { width: 100%; font: inherit; background: var(--bg); color: var(--text); border: 1px solid var(--line); border-radius: 8px; padding: 10px; }
  .row { display: flex; gap: 8px; }
</style>
