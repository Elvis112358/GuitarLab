<script lang="ts">
  // Objašnjenje ⓘ uz kontrolu čija upotreba nije očigledna (spec tekst uz pjesmu, 5c): otvara se na prelaz mišem
  // i na fokus tastaturom, zatvara kad miš ili fokus odu, ili na Esc.
  let { label, text }: { label: string; text: string } = $props();
  const id = $props.id();
  let open = $state(false);
</script>

<span class="tip" role="presentation" onmouseenter={() => (open = true)} onmouseleave={() => (open = false)}
  onfocusin={() => (open = true)} onfocusout={() => (open = false)}>
  <button type="button" class="ico" aria-label="Kako se koristi: {label}" aria-describedby="tip-{id}"
    onkeydown={(e) => { if (e.key === "Escape" && open) { e.stopPropagation(); open = false; } }}>
    <span class="icon" aria-hidden="true">info</span>
  </button>
  <span role="tooltip" id="tip-{id}" class="box" class:open><span class="arrow" aria-hidden="true"></span><b>{label}</b>{text}</span>
</span>

<style>
  .tip { position: relative; display: inline-flex; flex: none; vertical-align: middle; }
  .ico { width: 36px; height: 36px; display: inline-flex; align-items: center; justify-content: center; padding: 0; border: 0;
    border-radius: 50%; background: transparent; color: var(--muted); cursor: help; }
  .ico:hover { color: var(--text); }
  .ico .icon { font-size: 20px; }
  .box { display: none; position: absolute; z-index: 30; top: calc(100% + 12px); right: -8px; width: 280px; padding: 12px 14px;
    border-radius: 10px; background: var(--text); color: var(--bg); text-align: left; white-space: normal;
    box-shadow: 0 10px 28px rgba(0, 0, 0, .5); font: 400 13.5px/1.45 var(--f-body); letter-spacing: 0; text-transform: none; }
  .box.open { display: block; }
  .arrow { position: absolute; top: -6px; right: 22px; width: 12px; height: 12px; background: var(--text); transform: rotate(45deg); }
  b { display: block; margin-bottom: 4px; font-weight: 700; }
</style>
