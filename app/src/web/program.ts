// Program GuitarLab na korisnikovom računaru (127.0.0.1): da li radi i predaja naloga (desktop/guard.py WEB_ROUTES).

const local = (port: number, path: string) => `http://127.0.0.1:${port}${path}`;

export async function pingProgram(port = 47800, fetchFn: typeof fetch = (...a) => fetch(...a)): Promise<{ verzija: string } | null> {
  const ctl = new AbortController();
  const t = setTimeout(() => ctl.abort(), 1500);
  try {
    const r = await fetchFn(local(port, "/api/ping"), { signal: ctl.signal });
    if (!r.ok) return null;
    const d = await r.json();
    return d?.app === "guitarlab" ? { verzija: String(d.verzija ?? "") } : null;
  } catch {
    return null;
  } finally {
    clearTimeout(t);
  }
}

export async function handToProgram(port: number, refresh: string, fetchFn: typeof fetch = (...a) => fetch(...a)) {
  let r: Response;
  try {
    r = await fetchFn(local(port, "/api/nalog"), {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh }),
    });
  } catch {
    throw new Error("Program ne odgovara; da li je pokrenut na ovom računaru?");
  }
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof d?.error === "string" ? d.error : `Greška programa (${r.status})`);
  return d as { prijavljen: boolean; ime?: string };
}

// Ping na 127.0.0.1 samo u pregledniku koji je već povezao program: preglednici (Local Network Access) pitaju
// korisnika za dozvolu, pa ga posjetioci Zajednice ne smiju dobiti bez razloga.
const PROGRAM_KEY = "guitarlab.program";
type Store = Pick<Storage, "getItem" | "setItem">;

export function knownProgramPort(store: Store): number | null {
  const raw = store.getItem(PROGRAM_KEY);
  if (!raw || !/^\d{4,5}$/.test(raw)) return null;
  const port = Number(raw);
  return port >= 1024 && port <= 65535 ? port : null;
}

export function rememberProgram(store: Store, port: number): void {
  store.setItem(PROGRAM_KEY, String(port));
}
