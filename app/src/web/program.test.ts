import { describe, expect, test } from "vitest";
import { handToProgram, pingProgram } from "./program";

const ok = (body: unknown, status = 200) => async () =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("program na računaru", () => {
  test("pingProgram prepozna GuitarLab", async () => {
    const seen: string[] = [];
    const f = async (u: string | URL | Request) => { seen.push(String(u)); return ok({ app: "guitarlab", verzija: "0.1.0" })(); };
    expect(await pingProgram(47800, f as typeof fetch)).toEqual({ verzija: "0.1.0" });
    expect(seen).toEqual(["http://127.0.0.1:47800/api/ping"]);
  });

  test("pingProgram: nema programa ili nešto drugo na portu", async () => {
    expect(await pingProgram(47800, (async () => { throw new TypeError("refused"); }) as typeof fetch)).toBeNull();
    expect(await pingProgram(47800, ok({ app: "drugo" }) as typeof fetch)).toBeNull();
    expect(await pingProgram(47800, ok({}, 403) as typeof fetch)).toBeNull();
  });

  test("handToProgram šalje samo refresh na 127.0.0.1", async () => {
    let req: [string, RequestInit | undefined] | null = null;
    const f = async (u: string | URL | Request, init?: RequestInit) => {
      req = [String(u), init];
      return ok({ prijavljen: true, ime: "Ana" })();
    };
    expect(await handToProgram(47811, "R9", f as typeof fetch)).toEqual({ prijavljen: true, ime: "Ana" });
    expect(req![0]).toBe("http://127.0.0.1:47811/api/nalog");
    expect(JSON.parse(String(req![1]!.body))).toEqual({ refresh: "R9" });
  });

  test("handToProgram: greška programa", async () => {
    await expect(handToProgram(47811, "R9", ok({ error: "Prijava je istekla" }, 401) as typeof fetch))
      .rejects.toThrow("Prijava je istekla");
  });
});
