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
