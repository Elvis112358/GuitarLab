<script lang="ts">
  import Nav from "./components/Nav.svelte";
  import KodTraka from "./components/KodTraka.svelte";
  import Biblioteka from "./screens/Biblioteka.svelte";
  import Player from "./screens/Player.svelte";
  import Editor from "./screens/Editor.svelte";
  import Zajednica from "./screens/Zajednica.svelte";
  import { guard, historyMove, parseHash, type Route } from "./lib/router";
  import { isUser, loadInfo, sistem } from "./lib/info.svelte";

  loadInfo();

  let route: Route = $state(parseHash(location.hash));
  $effect(() => {
    let current = location.hash;
    const update = () => {
      if (location.hash === current) return;
      if (guard.leave && !guard.leave()) {
        history.replaceState(null, "", current || "#/");
        return;
      }
      current = location.hash;
      route = parseHash(current);
    };
    addEventListener("hashchange", update);
    return () => removeEventListener("hashchange", update);
  });

  // Prozor programa nema dugmad preglednika: Alt+strelice i bočna dugmad miša idu nazad/naprijed.
  $effect(() => {
    const move = (e: KeyboardEvent | MouseEvent) => {
      const d = historyMove(e);
      if (!d) return;
      e.preventDefault();
      history.go(d);
    };
    addEventListener("keydown", move);
    addEventListener("mouseup", move);
    return () => {
      removeEventListener("keydown", move);
      removeEventListener("mouseup", move);
    };
  });
</script>

<Nav current={route.name} />
{#if sistem.info?.nacin === "admin" && sistem.info.kod}<KodTraka />{/if}
<main>
  {#if route.name === "biblioteka"}
    <Biblioteka />
  {:else if route.name === "player"}
    {#key route.id}<Player id={route.id} t={route.t} />{/key}
  {:else if isUser()}
    <Biblioteka /><!-- korisnička verzija nema editor akorada ni Iz zajednice -->
  {:else if route.name === "zajednica"}
    <Zajednica />
  {:else}
    {#key route.id}<Editor id={route.id} t={route.t} pogled={route.pogled} />{/key}
  {/if}
</main>

<style>
  main { padding: 24px 32px 48px; max-width: 1400px; margin: 0 auto; }
</style>
