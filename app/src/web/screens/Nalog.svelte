<script lang="ts">
  // Nalog: ime i email, i pristanak da se izmjene (javne verzije i ispravke) koriste za učenje modela (zadano uključeno).
  import { message, server, session } from "../state.svelte";
  import type { Korisnik } from "../types";

  let me = $state<Korisnik | null>(null);
  let busy = $state(false);
  let error = $state("");
  let notice = $state("");

  $effect(() => {
    server.call<Korisnik>("GET", "/api/me").then((u) => (me = u)).catch((e) => (error = message(e)));
  });

  async function setTraining(box: HTMLInputElement) {
    busy = true; error = ""; notice = "";
    try {
      me = await server.call<Korisnik>("PATCH", "/api/me", { salje_ispravke: box.checked });
      notice = me.salje_ispravke ? "Uključeno." : "Isključeno: tvoje izmjene se više ne uzimaju za učenje modela.";
    } catch (e) {
      box.checked = !box.checked; // kvačica pokazuje stanje na serveru, ne neuspjelu izmjenu
      error = message(e);
    } finally {
      busy = false;
    }
  }
</script>

<h1>Nalog</h1>
{#if error && !me}
  <p class="error" role="alert">{error}</p>
{:else if !me}
  <p class="muted" role="status">Učitavam…</p>
{:else}
  <section class="panel box">
    <h2 class="label">Prijavljen</h2>
    <p><strong>{me.ime || session.user?.ime}</strong> <span class="muted">{me.email}</span></p>
  </section>
  <section class="panel box">
    <h2 class="label">Učenje modela</h2>
    <label class="check">
      <input type="checkbox" checked={me.salje_ispravke ?? true} disabled={busy} onchange={(e) => setTraining(e.currentTarget)} />
      Moje izmjene smiju se koristiti za učenje modela
    </label>
    <p class="muted small">Tvoje javne verzije i ispravke akorada pomažu da prepoznavanje akorada bude tačnije.
      Audio nikad ne ide na server. <a href="/privatnost">Šta čuvamo</a></p>
    {#if notice}<p class="muted" role="status">{notice}</p>{/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .box { padding: 14px; display: grid; gap: 10px; max-width: 560px; margin-bottom: 16px; }
  .box h2, .box p { margin: 0; }
  .check { display: flex; gap: 8px; align-items: center; min-height: 44px; }
  .small { font-size: 13px; }
</style>
