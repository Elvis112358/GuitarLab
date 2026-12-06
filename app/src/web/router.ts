// Hash rute web aplikacije.

export type WebRoute =
  | { name: "zajednica" }
  | { name: "pjesma"; id: number }
  | { name: "verzija"; id: number }
  | { name: "moje" }
  | { name: "prijedlozi" }
  | { name: "obavjestenja" }
  | { name: "prijava" }
  | { name: "nalog" }
  | { name: "povezi"; port: number | null };

const SIMPLE = ["moje", "prijedlozi", "obavjestenja", "prijava", "nalog"] as const;

export function parseWebHash(hash: string): WebRoute {
  const h = hash.replace(/^#/, "") || "/";
  const id = /^\/(pjesma|verzija)\/(\d{1,9})$/.exec(h);
  if (id) return { name: id[1] as "pjesma" | "verzija", id: Number(id[2]) };
  for (const s of SIMPLE) if (h === `/${s}`) return { name: s };
  const p = /^\/povezi-program(?:\?port=(\d{4,5}))?$/.exec(h);
  if (/^\/povezi-program(\?|$)/.test(h)) {
    const port = p?.[1] ? Number(p[1]) : NaN;
    return { name: "povezi", port: port >= 1024 && port <= 65535 ? port : null };
  }
  return { name: "zajednica" };
}

export function webHref(r: WebRoute): string {
  switch (r.name) {
    case "zajednica": return "#/";
    case "pjesma": case "verzija": return `#/${r.name}/${r.id}`;
    case "povezi": return r.port ? `#/povezi-program?port=${r.port}` : "#/povezi-program";
    default: return `#/${r.name}`;
  }
}
