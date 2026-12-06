// Nalog programa na serveru i objava verzije (prikaz); stanje dolazi iz /api/nalog i /api/songs/<id>/objava.
import type { Nalog, Objava } from "./types";

export function connectUrl(web: string, port: string): string {
  return `${web.replace(/\/+$/, "")}/#/povezi-program?port=${encodeURIComponent(port)}`;
}

export function nalogLabel(n: Nalog): string | null {
  if (!n.server) return null;
  if (!n.prijavljen) return "Poveži nalog";
  return n.ime || n.email || "Nalog";
}

export function objavaText(o: Objava): string {
  return o.version_id === null ? "Nije objavljeno" : `Objavljeno · revizija ${o.revizija}`;
}
