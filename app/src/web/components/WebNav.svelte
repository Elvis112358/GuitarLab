<script lang="ts">
  // Navigacija weba (CLAUDE.md: Zajednica, Moja biblioteka → Moje verzije, Prijedlozi s brojačem, obavještenja, nalog).
  import { knownProgramPort, pingProgram } from "../program";
  import { config, refreshCounts, server, session } from "../state.svelte";

  let { current }: { current: string } = $props();
  let program = $state<{ verzija: string } | null | undefined>(undefined);
  let programPort = $state(47800);

  $effect(() => {
    const port = knownProgramPort(localStorage);  // bez povezanog programa nema pinga (upit preglednika)
    if (port) { programPort = port; pingProgram(port).then((p) => (program = p)); }
    else program = null;
  });
  $effect(() => {
    void current;
    refreshCounts();  // brojači se osvježe pri svakoj promjeni ekrana
  });

  async function logout() {
    await server.logout();
    location.hash = "#/";
  }
</script>

<header>
  <a class="logo" href="#/"><span class="lamp" aria-hidden="true"></span>GuitarLab</a>
  <nav aria-label="Glavni meni">
    <a href="#/" aria-current={current === "zajednica" || current === "pjesma" || current === "verzija" ? "page" : undefined}>Zajednica</a>
    {#if session.user}
      <a href="#/moje" aria-current={current === "moje" ? "page" : undefined}>Moje verzije</a>
      <a href="#/prijedlozi" aria-current={current === "prijedlozi" ? "page" : undefined}>
        Prijedlozi{#if session.pending}<span class="badge" aria-label="{session.pending} na čekanju">{session.pending}</span>{/if}
      </a>
    {/if}
  </nav>
  <div class="right">
    {#if program}
      <a class="btn" href="http://127.0.0.1:{programPort}/" target="_blank" rel="noopener"><span class="icon" aria-hidden="true">computer</span>Otvori program</a>
    {:else if program === null && config.programUrl}
      <a class="btn" href={config.programUrl} target="_blank" rel="noopener"><span class="icon" aria-hidden="true">download</span>Preuzmi program</a>
    {/if}
    {#if session.user}
      <a class="btn bell" href="#/obavjestenja" aria-label="Obavještenja{session.unread ? `, ${session.unread} novih` : ''}">
        <span class="icon" aria-hidden="true">notifications</span>{#if session.unread}<span class="badge">{session.unread}</span>{/if}
      </a>
      <a class="who" href="#/nalog" aria-current={current === "nalog" ? "page" : undefined} aria-label="Nalog: {session.user.ime || session.user.email}"><span class="icon" aria-hidden="true">account_circle</span><span class="name">{session.user.ime || session.user.email}</span></a>
      <button class="btn" type="button" onclick={logout}>Odjavi</button>
    {:else if session.ready}
      <a class="btn pri" href="#/prijava">Prijava</a>
    {/if}
  </div>
</header>

<style>
  header {
    display: flex; flex-wrap: wrap; align-items: center; gap: 10px 24px; padding: 12px 32px; border-bottom: 1px solid var(--line);
  }
  .logo {
    font-family: var(--f-head); font-weight: 700; font-size: 26px; line-height: 1; letter-spacing: .1em;
    text-transform: uppercase; display: inline-flex; align-items: center; gap: 8px; text-decoration: none; min-height: 44px;
  }
  .lamp { width: 9px; height: 9px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }
  nav { display: flex; flex-wrap: wrap; flex: 1; }
  nav a {
    min-height: 44px; padding: 0 14px; border-radius: 8px; font-weight: 500; display: inline-flex; align-items: center;
    gap: 6px; text-decoration: none;
  }
  nav a[aria-current="page"] { background: var(--panel); box-shadow: inset 0 -2px 0 var(--accent); }
  .right { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  .who { display: inline-flex; align-items: center; gap: 6px; min-height: 44px; color: var(--muted); text-decoration: none; }
  .who:hover, .who[aria-current="page"] { color: var(--text); }
  .badge {
    min-width: 20px; height: 20px; padding: 0 6px; border-radius: 999px; background: var(--accent); color: var(--bg);
    font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center;
  }
  .bell { position: relative; }
  @media (max-width: 640px) {
    header { padding: 8px 14px; justify-content: space-between; row-gap: 4px; }
    .who .name { display: none; }
    nav { order: 3; flex: 1 0 100%; flex-wrap: nowrap; overflow-x: auto; }
    nav a { flex: none; padding: 0 10px; }
  }
</style>
