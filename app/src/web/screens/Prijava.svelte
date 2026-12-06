<script lang="ts">
  // Prijava Googleom (Google Identity Services): ID token → naši tokeni (server POST /api/auth/google).
  import { config, message, refreshCounts, server, session } from "../state.svelte";

  let { poruka = "" }: { poruka?: string } = $props();
  let error = $state("");
  let slot: HTMLDivElement | undefined = $state();

  type Gis = { accounts: { id: { initialize(o: object): void; renderButton(el: HTMLElement, o: object): void } } };

  function loadGis(): Promise<Gis> {
    const w = window as unknown as { google?: Gis };
    if (w.google?.accounts) return Promise.resolve(w.google);
    return new Promise((ok, fail) => {
      const s = document.createElement("script");
      s.src = "https://accounts.google.com/gsi/client";
      s.async = true;
      s.onload = () => (w.google ? ok(w.google) : fail(new Error("Google prijava se nije učitala")));
      s.onerror = () => fail(new Error("Google prijava se nije učitala; provjeri internet vezu"));
      document.head.appendChild(s);
    });
  }

  $effect(() => {
    if (!config.googleClientId || session.user || !slot) return;
    const el = slot;
    loadGis().then((g) => {
      g.accounts.id.initialize({
        client_id: config.googleClientId,
        callback: async (r: { credential: string }) => {
          error = "";
          try {
            await server.login(r.credential);
            await refreshCounts();
            if (location.hash.startsWith("#/prijava")) location.hash = "#/";
          } catch (e) {
            error = message(e);
          }
        },
      });
      g.accounts.id.renderButton(el, { theme: "outline", size: "large", text: "signin_with", shape: "pill" });
    }).catch((e) => (error = message(e)));
  });
</script>

<section class="prijava panel">
  <h1>Prijava</h1>
  {#if poruka}<p>{poruka}</p>{/if}
  {#if session.user}
    <p>Prijavljen si kao <strong>{session.user.ime || session.user.email}</strong>.</p>
    <a class="btn" href="#/">Zajednica</a>
  {:else if !config.googleClientId}
    <p class="error" role="alert">Prijava nije podešena (nema Google client ID-a u ovom buildu).</p>
  {:else}
    <p class="muted">Nalog treba za objavu verzija, saradnju, prijedloge i glasanje. Čitanje akorada radi i bez prijave.</p>
    <div bind:this={slot} class="gis"></div>
    <p class="muted"><a href="/privatnost.html">Šta čuvamo o tebi (privatnost)</a></p>
  {/if}
  {#if error}<p class="error" role="alert">{error}</p>{/if}
</section>

<style>
  .prijava { max-width: 480px; margin: 40px auto; padding: 28px; display: grid; gap: 12px; }
  h1 { font-family: var(--f-head); font-size: 34px; margin: 0; letter-spacing: .04em; }
  /* Googleovo dugme je iframe svijetle šeme; uz tamnu šemu stranice preglednik iza njega crta bijelu podlogu */
  .gis { min-height: 44px; color-scheme: light; justify-self: start; }
  .error { color: var(--err); }
</style>
