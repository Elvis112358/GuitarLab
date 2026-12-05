<script lang="ts">
  // <dialog> s showModal; Esc zove oncancel (pozivalac odlučuje da li se zatvara).
  import type { Snippet } from "svelte";
  let { open, label, wide = false, oncancel, children }: {
    open: boolean; label: string; wide?: boolean; oncancel: () => void; children: Snippet;
  } = $props();
  let dlg: HTMLDialogElement;
  $effect(() => {
    if (open && !dlg.open) dlg.showModal();
    else if (!open && dlg.open) dlg.close();
  });
</script>

<dialog bind:this={dlg} class:wide aria-label={label} oncancel={(e) => { e.preventDefault(); oncancel(); }}>
  {#if open}{@render children()}{/if}
</dialog>

<style>
  dialog { background: var(--panel); color: var(--text); border: 1px solid var(--accent); border-radius: 12px; padding: 20px 24px; max-width: 460px; }
  dialog.wide { width: min(1100px, 95vw); max-width: none; }
  dialog::backdrop { background: rgba(0, 0, 0, .6); }
  dialog :global(p) { margin: 0 0 14px; }
  dialog :global(.row) { display: flex; gap: 8px; justify-content: flex-end; flex-wrap: wrap; }
  dialog :global(.danger) { background: #b3402a; border-color: #b3402a; color: var(--text); font-weight: 600; }
</style>
