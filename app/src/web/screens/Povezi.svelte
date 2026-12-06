<script lang="ts">
  // Povezivanje programa na računaru s nalogom: zaseban token za program (server) → program na 127.0.0.1.
  import Prijava from "./Prijava.svelte";
  import { handToProgram, pingProgram, rememberProgram } from "../program";
  import { config, message, server, session } from "../state.svelte";

  let { port }: { port: number | null } = $props();
  let program = $state<{ verzija: string } | null | undefined>(undefined);
  let busy = $state(false);
  let done = $state("");
  let error = $state("");

  $effect(() => {
    if (port) pingProgram(port).then((p) => (program = p));
  });

  async function connect() {
    if (!port) return;
    busy = true; error = "";
    try {
      const t = await server.call<{ refresh: string }>("POST", "/api/auth/program");
      const r = await handToProgram(port, t.refresh);
      rememberProgram(localStorage, port);
      done = r.ime || session.user?.ime || "";
    } catch (e) {
      error = message(e);
    } finally {
      busy = false;
    }
  }
</script>

{#if !session.user}
  <Prijava poruka="Prijavi se, pa poveži program na ovom računaru s nalogom." />
{:else}
  <section class="povezi panel">
    <h1>Poveži program</h1>
    {#if !port}
      <p class="error" role="alert">Neispravan link: otvori ga ponovo dugmetom „Poveži nalog“ u programu.</p>
    {:else if done}
      <p role="status">Program je povezan s nalogom <strong>{done}</strong>. Možeš zatvoriti ovu karticu i vratiti se u program.</p>
    {:else if program === undefined}
      <p class="muted" role="status">Tražim program na ovom računaru…</p>
    {:else if program === null}
      <p>Program GuitarLab ne odgovara na ovom računaru (port {port}). Pokreni ga, pa osvježi stranicu.</p>
      {#if config.programUrl}<a class="btn" href={config.programUrl} target="_blank" rel="noopener">Preuzmi program</a>{/if}
    {:else}
      <p>Program {program.verzija} na ovom računaru će objavljivati verzije s nalogom
        <strong>{session.user.ime || session.user.email}</strong>. Audio i trake ostaju na računaru.</p>
      <button class="btn pri" type="button" disabled={busy} onclick={connect}>{busy ? "Povezujem…" : "Poveži program"}</button>
    {/if}
    {#if error}<p class="error" role="alert">{error}</p>{/if}
  </section>
{/if}

<style>
  .povezi { max-width: 560px; margin: 40px auto; padding: 28px; display: grid; gap: 12px; justify-items: start; }
  h1 { font-family: var(--f-head); font-size: 34px; margin: 0; letter-spacing: .04em; }
  .error { color: var(--err); }
</style>
