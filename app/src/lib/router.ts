// Hash rute: #/ (biblioteka), #/zajednica (Iz zajednice, admin), #/pjesma/<id> (player), #/pjesma/<id>/uredi (editor akorada).

export type Route = { name: "biblioteka" } | { name: "zajednica" } | { name: "player"; id: string } | { name: "editor"; id: string };

export function parseHash(hash: string): Route {
  if (hash === "#/zajednica") return { name: "zajednica" };
  const m = /^#\/pjesma\/([^/]+)(\/uredi)?$/.exec(hash);
  if (!m) return { name: "biblioteka" };
  let id: string;
  try {
    id = decodeURIComponent(m[1]);
  } catch {
    return { name: "biblioteka" };
  }
  return m[2] ? { name: "editor", id } : { name: "player", id };
}

export function href(r: Route): string {
  if (r.name === "biblioteka") return "#/";
  if (r.name === "zajednica") return "#/zajednica";
  const base = `#/pjesma/${encodeURIComponent(r.id)}`;
  return r.name === "editor" ? `${base}/uredi` : base;
}

/** Ekran s nespremljenim izmjenama postavi `leave`; vraća false ako korisnik ostaje. */
export const guard: { leave: (() => boolean) | null } = { leave: null };
