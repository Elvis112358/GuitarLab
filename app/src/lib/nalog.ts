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

const YT_HOSTS = new Set(["youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"]);

// ID videa iz YouTube linka (isto pravilo kao desktop/izvor.py i server); null ako link nije video.
export function youtubeId(link: string): string | null {
  let u: URL;
  try { u = new URL(link.trim()); } catch { return null; }
  if (u.protocol !== "https:") return null;
  const host = u.hostname.toLowerCase();
  const parts = u.pathname.split("/").filter(Boolean);
  let vid: string | null = null;
  if (host === "youtu.be") vid = parts.length === 1 ? parts[0] : null;
  else if (YT_HOSTS.has(host)) {
    if (parts.length === 1 && parts[0] === "watch") vid = u.searchParams.get("v");
    else if (parts.length === 2 && ["shorts", "embed", "live", "v"].includes(parts[0])) vid = parts[1];
  }
  return vid && /^[A-Za-z0-9_-]{11}$/.test(vid) ? vid : null;
}
