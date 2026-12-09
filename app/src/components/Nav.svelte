<script lang="ts">
  // Navigacija s platna (Nav.dc.html): Moja biblioteka i nalog na serveru (ako program ima adresu servera).
  import * as api from "../lib/api";
  import { sistem } from "../lib/info.svelte";
  import { connectUrl, nalogLabel } from "../lib/nalog";
  import OProgramu from "./OProgramu.svelte";
  import type { Nalog } from "../lib/types";

  let { current = "biblioteka" }: { current?: string } = $props();

  let nalog = $state<Nalog | null>(null);
  let waiting = $state(false);
  let about = $state(false);
  let error = $state("");
  const label = $derived(nalog ? nalogLabel(nalog) : null);

  $effect(() => {
    api.nalog().then((n) => (nalog = n)).catch(() => (nalog = null));
  });

  function connect() {
    if (!nalog?.web) return;
    error = "";
    window.open(connectUrl(nalog.web, location.port || "47800"), "_blank", "noopener");
    waiting = true;
    const end = Date.now() + 3 * 60_000;  // web stranica predaje nalog programu; ovdje samo čekamo
    const poll = async () => {
      try {
        nalog = await api.nalog();
      } catch { /* program se možda gasi */ }
      if (nalog?.prijavljen || Date.now() > end) waiting = false;
      else setTimeout(poll, 3000);
    };
    setTimeout(poll, 3000);
  }

  function back() {
    if (history.length > 1) history.back();
    else location.hash = "#/";
  }

  async function logout() {
    try {
      nalog = await api.odjava();
    } catch (e) {
      error = e instanceof Error ? e.message : String(e);
    }
  }
</script>

<header>
  {#if current !== "biblioteka"}
    <button class="btn back" type="button" onclick={back} aria-label="Nazad" title="Nazad (Alt+←)">
      <span class="material-symbols-rounded" aria-hidden="true">arrow_back</span>
    </button>
  {/if}
  <a class="logo" href="#/"><span class="lamp" aria-hidden="true"></span>GuitarLab</a>
  <nav aria-label="Glavni meni">
    <a href="#/" aria-current={current === "biblioteka" ? "page" : undefined}>Moja biblioteka</a>
    {#if sistem.info?.nacin === "admin" && nalog?.server}
      <a href="#/zajednica" aria-current={current === "zajednica" ? "page" : undefined}>Iz zajednice</a>
    {/if}
  </nav>
  {#if sistem.info}
    <button class="btn ver" type="button" onclick={() => (about = true)} aria-label="O programu, verzija {sistem.info.verzija}">
      v{sistem.info.verzija}
    </button>
  {/if}
  {#if nalog && label}
    <div class="nalog">
      {#if nalog.prijavljen}
        <span class="who"><span class="material-symbols-rounded" aria-hidden="true">account_circle</span>{label}</span>
        <button class="btn" type="button" onclick={logout}>Odjavi</button>
      {:else if nalog.web}
        <button class="btn" type="button" disabled={waiting} onclick={connect}>
          {waiting ? "Čekam prijavu na webu…" : label}
        </button>
      {/if}
      {#if error}<span class="error" role="alert">{error}</span>{/if}
    </div>
  {/if}
</header>
<OProgramu open={about} onclose={() => (about = false)} />

<style>
  header {
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px 24px;
    padding: 14px 32px; border-bottom: 1px solid var(--line);
  }
  .logo {
    font-family: var(--f-head); font-weight: 700; font-size: 26px; line-height: 1; letter-spacing: .1em;
    text-transform: uppercase; display: inline-flex; align-items: center; gap: 8px; text-decoration: none; min-height: 44px;
  }
  .lamp { width: 9px; height: 9px; border-radius: 50%; background: var(--accent); box-shadow: 0 0 10px var(--accent); }
  nav { flex: 1; }
  nav a {
    min-height: 44px; padding: 0 16px; border-radius: 8px; font-weight: 500; display: inline-flex; align-items: center;
    text-decoration: none;
  }
  nav a[aria-current="page"] { background: var(--panel); box-shadow: inset 0 -2px 0 var(--accent); }
  .nalog { display: flex; align-items: center; gap: 12px; }
  .who { display: inline-flex; align-items: center; gap: 6px; color: var(--muted); }
  .btn { min-height: 44px; }
  .back { min-width: 44px; padding: 0; display: inline-grid; place-items: center; margin-right: -12px; }
  .ver { color: var(--muted); font-variant-numeric: tabular-nums; }
  .error { color: var(--err); }
</style>
