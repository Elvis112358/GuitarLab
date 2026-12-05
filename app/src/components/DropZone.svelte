<script lang="ts">
  // Prevuci ili izaberi mp3/wav; drugi tipovi se ne šalju.
  let { onfiles }: { onfiles: (files: File[]) => void } = $props();
  let over = $state(false);
  let note = $state("");

  function take(list: FileList | null | undefined) {
    const all = Array.from(list ?? []);
    const ok = all.filter((f) => /\.(mp3|wav)$/i.test(f.name));
    note = ok.length < all.length ? "Samo mp3 ili wav; ostali fajlovi su preskočeni." : "";
    if (ok.length) onfiles(ok);
  }
</script>

<label class:over
  ondragover={(e) => { e.preventDefault(); over = true; }}
  ondragleave={() => (over = false)}
  ondrop={(e) => { e.preventDefault(); over = false; take(e.dataTransfer?.files); }}>
  <span class="txt">
    <span class="icon big" aria-hidden="true">music_note</span>
    <span>
      <span class="title">Prevuci pjesmu ovdje ili je izaberi</span>
      <span class="muted sub">mp3 ili wav. Program razdvoji trake i prepozna akorde i tempo; pjesma ide u „Moje pjesme“.</span>
      {#if note}<span class="sub warn">{note}</span>{/if}
    </span>
  </span>
  <input type="file" accept=".mp3,.wav,audio/mpeg,audio/wav" multiple onchange={(e) => take(e.currentTarget.files)} />
  <span class="btn pri">Dodaj pjesmu</span>
</label>

<style>
  label { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 16px; padding: 22px 24px;
    border: 2px dashed var(--line); border-radius: 12px; cursor: pointer; position: relative; }
  label.over { border-color: var(--accent); background: var(--panel); }
  .txt { display: flex; align-items: center; gap: 16px; }
  .big { font-size: 40px; color: var(--accent); }
  .title { display: block; font-weight: 600; font-size: 17px; }
  .sub { display: block; font-size: 14px; }
  .warn { color: var(--accent); }
  input { position: absolute; opacity: 0; width: 1px; height: 1px; }
</style>
