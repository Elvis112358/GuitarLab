<script lang="ts">
  // Navigacija s platna (Nav.dc.html); u fazi 4 samo „Moja biblioteka“.
  let { current = "biblioteka" }: { current?: string } = $props();
</script>

<header>
  <a class="logo" href="#/"><span class="lamp" aria-hidden="true"></span>GuitarLab</a>
  <nav aria-label="Glavni meni">
    <a href="#/" aria-current={current === "biblioteka" ? "page" : undefined}>Moja biblioteka</a>
  </nav>
</header>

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
  nav a {
    min-height: 44px; padding: 0 16px; border-radius: 8px; font-weight: 500; display: inline-flex; align-items: center;
    text-decoration: none;
  }
  nav a[aria-current="page"] { background: var(--panel); box-shadow: inset 0 -2px 0 var(--accent); }
</style>
