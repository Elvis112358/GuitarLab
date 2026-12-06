// Sesija web aplikacije: jedan klijent servera i stanje prijave za sve ekrane.
import { accountChanged, ServerClient } from "./server";
import type { Korisnik, Obavjestenje, Prijedlog } from "./types";

const env = import.meta.env as Record<string, string | undefined>;

export const config = {
  server: env.VITE_SERVER_URL || "http://127.0.0.1:8000",
  googleClientId: env.VITE_GOOGLE_CLIENT_ID || "",
  programUrl: env.VITE_PROGRAM_URL || "",
};

export const session = $state<{ user: Korisnik | null; ready: boolean; pending: number; unread: number }>({
  user: null, ready: false, pending: 0, unread: 0,
});

export const server = new ServerClient(config.server, undefined, localStorage, () => {
  // obnova tokena (svakih 15 min) daje novi objekat istog naloga: ekrani se ne učitavaju ponovo zbog nje
  if (accountChanged(session.user, server.user)) session.user = server.user;
});

export function message(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

/** Brojači u navigaciji (prijedlozi na čekanju, nepročitana obavještenja). */
export async function refreshCounts(): Promise<void> {
  if (!session.user) {
    session.pending = 0;
    session.unread = 0;
    return;
  }
  try {
    const [p, n] = await Promise.all([
      server.call<{ na_cekanju: Prijedlog[] }>("GET", "/api/my/proposals"),
      server.call<{ obavjestenja: Obavjestenje[]; neprocitano: number }>("GET", "/api/notifications"),
    ]);
    session.pending = p.na_cekanju.length;
    session.unread = n.neprocitano;
  } catch {
    // brojači nisu bitni za rad stranice
  }
}

export async function start(): Promise<void> {
  try {
    session.user = await server.restore();
  } catch {
    session.user = null;
  }
  session.ready = true;
  await refreshCounts();
}
