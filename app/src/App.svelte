<script lang="ts">
  import Nav from "./components/Nav.svelte";
  import Biblioteka from "./screens/Biblioteka.svelte";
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
    <Biblioteka />
  {:else}
    <p class="muted">{route.name}: {route.id}</p>
  {/if}
</main>

<style>
  main { padding: 24px 32px 48px; max-width: 1400px; margin: 0 auto; }
</style>
