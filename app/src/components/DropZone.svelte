<script lang="ts">
  // Prevuci ili izaberi mp3/wav; drugi tipovi se ne šalju. Admin bira nivo analize prekidačem pored dugmeta.
  import type { Nivo } from "../lib/types";
  import NivoPrekidac from "./NivoPrekidac.svelte";

  let { onfiles, admin = false, nivo = "srednja", procjene = { brza: null, srednja: null, duboka: null, korisnicka: null }, onnivo = () => {} }: {
    onfiles: (files: File[]) => void; admin?: boolean; nivo?: Nivo; procjene?: Record<Nivo, number | null>;
    onnivo?: (n: Nivo) => void;
  } = $props();
  const id = $props.id();
  let over = $state(false);
  let note = $state("");

  function take(list: FileList | null | undefined) {
    const all = Array.from(list ?? []);
    const ok = all.filter((f) => /\.(mp3|wav)$/i.test(f.name));
    note = ok.length < all.length ? "Samo mp3 ili wav; ostali fajlovi su preskočeni." : "";
    if (ok.length) onfiles(ok);
  }
</script>

<div class="zone" class:over role="presentation"
  ondragover={(e) => { e.preventDefault(); over = true; }}
  ondragleave={() => (over = false)}
  ondrop={(e) => { e.preventDefault(); over = false; take(e.dataTransfer?.files); }}>
  <label class="txt" for="pjesma-{id}">
    <span class="icon big" aria-hidden="true">music_note</span>
    <span>
      <span class="title">Prevuci pjesmu ovdje ili je izaberi</span>
      <span class="muted sub">{admin ? "mp3 ili wav" : "mp3 ili wav. Program razdvoji trake i prepozna akorde i tempo; pjesma ide u „Moje pjesme“."}</span>
      {#if note}<span class="sub warn">{note}</span>{/if}
    </span>
  </label>
  <input id="pjesma-{id}" type="file" accept=".mp3,.wav,audio/mpeg,audio/wav" multiple onchange={(e) => take(e.currentTarget.files)} />
  <div class="right">
    {#if admin}<NivoPrekidac {nivo} {procjene} onchange={onnivo} />{/if}
    <label class="btn pri" for="pjesma-{id}">Dodaj pjesmu</label>
  </div>
</div>

<style>
  .zone { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; padding: 22px 24px;
    border: 2px dashed var(--line); border-radius: 12px; position: relative; }
  .zone.over { border-color: var(--accent); background: var(--panel); }
  .txt { display: flex; align-items: center; gap: 16px; flex: 1 1 280px; cursor: pointer; }
  .right { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }
  .right .btn { cursor: pointer; }
  .big { font-size: 40px; color: var(--accent); }
  .title { display: block; font-weight: 600; font-size: 17px; }
  .sub { display: block; font-size: 14px; }
  .warn { color: var(--accent); }
  input { position: absolute; opacity: 0; width: 1px; height: 1px; }
  input:focus-visible + .right .btn { outline: 2px solid var(--accent); outline-offset: 2px; }
</style>
