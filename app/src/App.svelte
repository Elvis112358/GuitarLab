<script lang="ts">
  import Nav from "./components/Nav.svelte";
  import { parseHash, type Route } from "./lib/router";

  let route: Route = $state(parseHash(location.hash));
  $effect(() => {
    const update = () => (route = parseHash(location.hash));
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  });
</script>

<Nav current={route.name} />
<main>
  {#if route.name === "biblioteka"}
    <h1>Biblioteka</h1>
  {:else}
    <p class="muted">{route.name}: {route.id}</p>
  {/if}
</main>

<style>
  main { padding: 24px 32px 48px; max-width: 1400px; margin: 0 auto; }
  h1 { font-family: var(--f-head); font-weight: 700; font-size: 40px; margin: 0 0 8px; }
</style>
