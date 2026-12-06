// Klijent servera GuitarLaba za web: access token samo u memoriji, refresh u localStorage.
// Istovremeni zahtjevi s isteklim access tokenom čekaju JEDNU obnovu: dvije obnove istim refresh tokenom
// server bi shvatio kao krađu i odjavio korisnika svuda.
import type { Korisnik } from "./types";

export class ServerError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export interface KeyStore {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
  removeItem(k: string): void;
}

const KEY = "guitarlab.refresh";
type Tokens = { access: string; refresh: string; korisnik: Korisnik };

export class ServerClient {
  user: Korisnik | null = null;
  private access: string | null = null;
  private refreshing: Promise<boolean> | null = null;

  constructor(
    public base: string,
    private fetchFn: typeof fetch = (...a) => fetch(...a),
    private store: KeyStore = localStorage,
    private onchange: () => void = () => {},
  ) {
    this.base = base.replace(/\/+$/, "");
  }

  get loggedIn(): boolean {
    return this.store.getItem(KEY) !== null;
  }

  private async raw(method: string, path: string, body?: unknown, token?: string | null): Promise<[number, any]> {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (token) headers.Authorization = `Bearer ${token}`;
    let r: Response;
    try {
      r = await this.fetchFn(this.base + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) });
    } catch {
      throw new ServerError(0, "Server nije dostupan; provjeri internet vezu");
    }
    let data: any = {};
    try {
      data = await r.json();
    } catch {
      data = {};
    }
    return [r.status, data];
  }

  private fail(status: number, data: any): never {
    throw new ServerError(status, typeof data?.error === "string" ? data.error : `Greška servera (${status})`);
  }

  private accept(t: Tokens) {
    this.access = t.access;
    this.store.setItem(KEY, t.refresh);
    this.user = t.korisnik;
    this.onchange();
  }

  private forget() {
    const had = this.loggedIn || this.user !== null;
    this.access = null;
    this.user = null;
    this.store.removeItem(KEY);
    if (had) this.onchange();
  }

  /** Jedna obnova za sve koji čekaju; false = odjavljen. Kartice dijele localStorage: obnove se u pregledniku
   *  redaju bravom (Web Locks), a ako je druga kartica u međuvremenu zamijenila token, ponavlja se s njenim. */
  private refresh(): Promise<boolean> {
    if (!this.refreshing) {
      const run = async () => {
        for (let attempt = 0; attempt < 3; attempt++) {
          const token = this.store.getItem(KEY);
          if (!token) return false;
          const [status, data] = await this.raw("POST", "/api/auth/refresh", { refresh: token });
          if (status === 200) {
            this.accept(data);
            return true;
          }
          if (status !== 401) this.fail(status, data);
          const now = this.store.getItem(KEY);
          if (now && now !== token) continue; // druga kartica je obnovila: njen token vrijedi
          this.forget();
          return false;
        }
        return false;
      };
      const locks = typeof navigator !== "undefined" ? (navigator as Navigator & { locks?: LockManager }).locks : undefined;
      this.refreshing = (locks ? locks.request("guitarlab.refresh", run) : run()).finally(() => (this.refreshing = null));
    }
    return this.refreshing;
  }

  async login(idToken: string): Promise<Korisnik> {
    const [status, data] = await this.raw("POST", "/api/auth/google", { id_token: idToken });
    if (status !== 200) this.fail(status, data);
    this.accept(data);
    return data.korisnik;
  }

  async logout(): Promise<void> {
    const token = this.store.getItem(KEY);
    this.forget();
    if (token) {
      try {
        await this.raw("POST", "/api/auth/logout", { refresh: token });
      } catch {
        // server nedostupan: lokalno je odjava gotova
      }
    }
  }

  /** Učita korisnika ako postoji sačuvana prijava (pri otvaranju stranice). */
  async restore(): Promise<Korisnik | null> {
    if (!this.loggedIn) return null;
    return (await this.refresh()) ? this.user : null;
  }

  async call<T>(method: string, path: string, body?: unknown): Promise<T> {
    if (this.loggedIn && !this.access) await this.refresh();
    const used = this.access;
    let [status, data] = await this.raw(method, path, body, used);
    if (status === 401 && this.loggedIn) {
      // drugi zahtjev je možda već obnovio token dok je ovaj čekao: tada samo ponovi
      const ok = this.access !== used || (await this.refresh());
      if (ok) [status, data] = await this.raw(method, path, body, this.access);
    }
    if (status >= 400) this.fail(status, data);
    return data as T;
  }
}

/** Drugi nalog (prijava, odjava, drugi korisnik); obnova tokena istog naloga nije promjena. */
export function accountChanged(a: Korisnik | null, b: Korisnik | null): boolean {
  return (a?.id ?? null) !== (b?.id ?? null);
}
