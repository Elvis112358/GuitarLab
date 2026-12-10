// Hash rute: #/ (biblioteka), #/zajednica (Iz zajednice, admin), #/pjesma/<id> (player), #/pjesma/<id>/uredi (editor akorada).
// Player i editor primaju ?t=<sekunde> (Ispravi ovdje / Nazad u player), a editor i ?pogled=uz.

export type Route =
  | { name: "biblioteka" }
  | { name: "zajednica" }
  | { name: "player"; id: string; t?: number }
  | { name: "editor"; id: string; t?: number; pogled?: "uz" };

function time(x: string | null | undefined): number | undefined {
  if (x == null || x.trim() === "") return undefined;
  const t = Number(x);
  return Number.isFinite(t) && t >= 0 ? Math.round(t * 10) / 10 : undefined;
}

export function parseHash(hash: string): Route {
  if (hash === "#/zajednica") return { name: "zajednica" };
  const m = /^#\/pjesma\/([^/?]+)(\/uredi)?(?:\?(.*))?$/.exec(hash);
  if (!m) return { name: "biblioteka" };
  let id: string;
  try {
    id = decodeURIComponent(m[1]);
  } catch {
    return { name: "biblioteka" };
  }
  const q = new URLSearchParams(m[3] ?? "");
  const t = time(q.get("t"));
  const r: Route = m[2] ? { name: "editor", id } : { name: "player", id };
  if (t !== undefined) r.t = t;
  if (r.name === "editor" && q.get("pogled") === "uz") r.pogled = "uz";
  return r;
}

export function href(r: Route): string {
  if (r.name === "biblioteka") return "#/";
  if (r.name === "zajednica") return "#/zajednica";
  const base = `#/pjesma/${encodeURIComponent(r.id)}${r.name === "editor" ? "/uredi" : ""}`;
  const q = new URLSearchParams();
  const t = time(r.t === undefined ? undefined : String(r.t));
  if (t !== undefined) q.set("t", String(t));
  if (r.name === "editor" && r.pogled) q.set("pogled", r.pogled);
  const s = q.toString();
  return s ? `${base}?${s}` : base;
}

/** Ekran s nespremljenim izmjenama postavi `leave`; vraća false ako korisnik ostaje. */
export const guard: { leave: (() => boolean) | null } = { leave: null };

/** Nazad (-1) / naprijed (1) iz tastature (Alt+strelice) ili bočnih dugmadi miša; prozor programa nema dugmad preglednika. */
export function historyMove(e: { type: string; altKey?: boolean; key?: string; button?: number }): -1 | 0 | 1 {
  if (e.type === "keydown" && e.altKey) return e.key === "ArrowLeft" ? -1 : e.key === "ArrowRight" ? 1 : 0;
  if (e.type === "mouseup") return e.button === 3 ? -1 : e.button === 4 ? 1 : 0;
  return 0;
}
