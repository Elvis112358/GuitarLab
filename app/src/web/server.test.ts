import { describe, expect, test } from "vitest";
import { accountChanged, ServerClient, ServerError, type KeyStore } from "./server";

const BASE = "https://srv.example";
type Handler = (body: Record<string, unknown> | null, auth: string | null) => [number, unknown];

function memStore(): KeyStore & { m: Map<string, string> } {
  const m = new Map<string, string>();
  return { m, getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, v), removeItem: (k) => void m.delete(k) };
}

function fakeFetch(routes: Record<string, Handler>, log: string[]) {
  return async (url: string | URL | Request, init?: RequestInit) => {
    const u = String(url).replace(BASE, "");
    const key = `${init?.method ?? "GET"} ${u}`;
    log.push(key);
    await new Promise((r) => setTimeout(r, 1));
    const h = routes[key];
    const auth = new Headers(init?.headers).get("Authorization");
    const [status, body] = h ? h(init?.body ? JSON.parse(String(init.body)) : null, auth) : [404, { error: "Nema" }];
    return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
  };
}

const user = { id: 1, ime: "Ana", email: "ana@example.com" };

describe("ServerClient", () => {
  test("prijava čuva refresh, a access šalje kao Bearer", async () => {
    const log: string[] = [];
    const store = memStore();
    const c = new ServerClient(BASE, fakeFetch({
      "POST /api/auth/google": () => [200, { access: "A1", refresh: "R1", korisnik: user }],
      "GET /api/me": (_, auth) => (auth === "Bearer A1" ? [200, user] : [401, { error: "Potrebna je prijava" }]),
    }, log), store);
    await c.login("google-token");
    expect(store.m.get("guitarlab.refresh")).toBe("R1");
    expect(c.user?.ime).toBe("Ana");
    expect((await c.call<typeof user>("GET", "/api/me")).email).toBe("ana@example.com");
  });

  test("istekao access: jedna obnova i za dva istovremena zahtjeva", async () => {
    const log: string[] = [];
    const store = memStore();
    store.setItem("guitarlab.refresh", "R1");
    let refreshes = 0;
    const c = new ServerClient(BASE, fakeFetch({
      "POST /api/auth/refresh": (b) => {
        refreshes++;
        return b?.refresh === "R1" ? [200, { access: "A2", refresh: "R2", korisnik: user }] : [401, { error: "x" }];
      },
      "GET /api/my/versions": (_, auth) => (auth === "Bearer A2" ? [200, { verzije: [] }] : [401, { error: "x" }]),
    }, log), store);
    const [a, b] = await Promise.all([c.call("GET", "/api/my/versions"), c.call("GET", "/api/my/versions")]);
    expect(a).toEqual({ verzije: [] });
    expect(b).toEqual({ verzije: [] });
    expect(refreshes).toBe(1);
    expect(store.m.get("guitarlab.refresh")).toBe("R2");
  });

  test("access istekne usred rada: dva 401 odgovora, jedna obnova", async () => {
    const store = memStore();
    let refreshes = 0;
    let valid = "A1";
    const c = new ServerClient(BASE, fakeFetch({
      "POST /api/auth/google": () => [200, { access: "A1", refresh: "R1", korisnik: user }],
      "POST /api/auth/refresh": (b) => {
        refreshes++;
        valid = "A2";
        return b?.refresh === "R1" ? [200, { access: "A2", refresh: "R2", korisnik: user }] : [401, { error: "x" }];
      },
      "GET /api/me": (_, auth) => (auth === `Bearer ${valid}` ? [200, user] : [401, { error: "x" }]),
    }, []), store);
    await c.login("t");
    valid = "nijedan";
    const r = await Promise.all([c.call("GET", "/api/me"), c.call("GET", "/api/me"), c.call("GET", "/api/me")]);
    expect(r.every((u: any) => u.ime === "Ana")).toBe(true);
    expect(refreshes).toBe(1);
  });

  test("nevažeći refresh odjavljuje bez petlje", async () => {
    const log: string[] = [];
    const store = memStore();
    store.setItem("guitarlab.refresh", "STARI");
    let changes = 0;
    const c = new ServerClient(BASE, fakeFetch({
      "POST /api/auth/refresh": () => [401, { error: "Prijava je istekla; prijavi se ponovo" }],
      "GET /api/me": () => [401, { error: "Potrebna je prijava" }],
    }, log), store, () => changes++);
    await expect(c.call("GET", "/api/me")).rejects.toMatchObject({ status: 401 });
    expect(c.loggedIn).toBe(false);
    expect(store.m.has("guitarlab.refresh")).toBe(false);
    expect(log.filter((l) => l.includes("refresh")).length).toBe(1);
    expect(changes).toBeGreaterThan(0);
  });

  test("javni zahtjev bez prijave i poruka greške servera", async () => {
    const c = new ServerClient(BASE, fakeFetch({
      "GET /api/songs?q=smak": () => [200, { pjesme: [] }],
      "GET /api/versions/9": () => [404, { error: "Nema te verzije" }],
    }, []), memStore());
    expect(await c.call("GET", "/api/songs?q=smak")).toEqual({ pjesme: [] });
    const e = (await c.call("GET", "/api/versions/9").catch((x) => x)) as ServerError;
    expect(e).toBeInstanceOf(ServerError);
    expect(e.message).toBe("Nema te verzije");
  });

  test("odjava briše token i javlja serveru", async () => {
    const log: string[] = [];
    const store = memStore();
    const c = new ServerClient(BASE, fakeFetch({
      "POST /api/auth/google": () => [200, { access: "A1", refresh: "R1", korisnik: user }],
      "POST /api/auth/logout": (b) => (b?.refresh === "R1" ? [200, { ok: true }] : [400, {}]),
    }, log), store);
    await c.login("t");
    await c.logout();
    expect(c.loggedIn).toBe(false);
    expect(c.user).toBeNull();
    expect(log).toContain("POST /api/auth/logout");
  });
  test("dvije kartice obnavljaju isti token: druga koristi novi token prve, niko nije odjavljen", async () => {
    const store = memStore();
    store.setItem("guitarlab.refresh", "R1");
    const used = new Set<string>();
    let n = 1;
    const routes = {
      "POST /api/auth/refresh": (b: Record<string, unknown> | null): [number, unknown] => {
        const t = String(b?.refresh);
        if (used.has(t) || !t.startsWith("R")) return [401, { error: "Prijava je istekla" }];
        used.add(t);
        n += 1;
        return [200, { access: `A${n}`, refresh: `R${n}`, korisnik: user }];
      },
    };
    const a = new ServerClient(BASE, fakeFetch(routes, []), store);
    const b = new ServerClient(BASE, fakeFetch(routes, []), store);
    const [ua, ub] = await Promise.all([a.restore(), b.restore()]);
    expect(ua?.ime).toBe("Ana");
    expect(ub?.ime).toBe("Ana");
    expect(store.m.get("guitarlab.refresh")).toBe("R3");
  });
});

describe("accountChanged", () => {
  test("isti nalog s novim objektom (obnova tokena) nije promjena", () => {
    expect(accountChanged({ id: 1, ime: "Ana" }, { id: 1, ime: "Ana" })).toBe(false);
  });
  test("prijava, odjava i drugi nalog su promjena", () => {
    expect(accountChanged(null, { id: 1, ime: "Ana" })).toBe(true);
    expect(accountChanged({ id: 1, ime: "Ana" }, null)).toBe(true);
    expect(accountChanged({ id: 1, ime: "Ana" }, { id: 2, ime: "Bo" })).toBe(true);
    expect(accountChanged(null, null)).toBe(false);
  });
});
