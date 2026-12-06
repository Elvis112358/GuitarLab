<script lang="ts">
  import WebNav from "./components/WebNav.svelte";
  import Zajednica from "./screens/Zajednica.svelte";
  import Pjesma from "./screens/Pjesma.svelte";
  import Verzija from "./screens/Verzija.svelte";
  import Moje from "./screens/Moje.svelte";
  import Prijedlozi from "./screens/Prijedlozi.svelte";
  import Obavjestenja from "./screens/Obavjestenja.svelte";
  import Prijava from "./screens/Prijava.svelte";
  import Povezi from "./screens/Povezi.svelte";
  import Nalog from "./screens/Nalog.svelte";
  import { parseWebHash, type WebRoute } from "./router";
  import { session, start } from "./state.svelte";

  start();

  let route: WebRoute = $state(parseWebHash(location.hash));
  $effect(() => {
    const update = () => (route = parseWebHash(location.hash));
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  });
  const needsLogin = $derived(["moje", "prijedlozi", "obavjestenja", "nalog"].includes(route.name));
</script>

<WebNav current={route.name} />
<main>
  {#if !session.ready}
    <p class="muted" role="status">Učitavam…</p>
  {:else if needsLogin && !session.user}
    <Prijava poruka="Za ovu stranicu treba prijava." />
  {:else if route.name === "zajednica"}
    <Zajednica />
  {:else if route.name === "pjesma"}
    {#key route.id}<Pjesma id={route.id} />{/key}
  {:else if route.name === "verzija"}
    {#key route.id}<Verzija id={route.id} />{/key}
  {:else if route.name === "moje"}
    <Moje />
  {:else if route.name === "prijedlozi"}
    <Prijedlozi />
  {:else if route.name === "obavjestenja"}
    <Obavjestenja />
  {:else if route.name === "prijava"}
    <Prijava />
  {:else if route.name === "nalog"}
    <Nalog />
  {:else if route.name === "povezi"}
    <Povezi port={route.port} />
  {/if}
</main>

<style>
  main { padding: 24px 32px 48px; max-width: 1200px; margin: 0 auto; }
  @media (max-width: 640px) { main { padding: 16px 14px 40px; } }
</style>
