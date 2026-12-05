import { afterEach, describe, expect, test, vi } from "vitest";
import { ApiError, reviewPost, songUrl, songs } from "./api";

function reply(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

afterEach(() => vi.unstubAllGlobals());

describe("api", () => {
  test("songUrl encodes the whole id as one path segment", () => {
    expect(songUrl("batch2:A/B", "audio")).toBe("/api/songs/batch2%3AA%2FB/audio");
  });
  test("server error becomes ApiError with message and body", async () => {
    vi.stubGlobal("fetch", reply(409, { error: "Pregled nije pripremljen", priprema: true }));
    const err = (await reviewPost("training:x", "save", { data: {} }).catch((e) => e)) as ApiError;
    expect(err).toBeInstanceOf(ApiError);
    expect(err.status).toBe(409);
    expect(err.message).toBe("Pregled nije pripremljen");
    expect(err.body.priprema).toBe(true);
  });
  test("songs unwraps the list", async () => {
    vi.stubGlobal("fetch", reply(200, { songs: [{ id: "a" }] }));
    expect(await songs()).toEqual([{ id: "a" }]);
  });
  test("non-JSON error still has a message", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("pukao", { status: 500 })));
    const err = (await songs().catch((e) => e)) as ApiError;
    expect(err.status).toBe(500);
    expect(err.message).toMatch(/500/);
  });
});
