import { describe, expect, test } from "vitest";
import { megabytes, modelsView, programView, sistemPoll } from "./sistem";
import type { Info, Job } from "./types";

const job = (state: Job["state"], progress = 0, error: string | null = null): Job => ({
  id: "p1", song_id: "sistem:modeli", kind: "modeli", lane: "laki", steps: ["modeli"], state, command: "modeli",
  step: "modeli", progress, error, nivo: null, phases: [], pocetak: 0, korak_pocetak: null,
});

function info(modeli: Partial<NonNullable<Info["modeli"]>> | null, program: Info["program"] = null): Info {
  return {
    nacin: "korisnik", verzija: "0.1.0", izmjene: [], program,
    modeli: modeli === null ? null : { spremno: false, verzija: null, dostupna: "2026.12.06", za_preuzimanje: 150_000_000,
      azurno: false, treba_novi_program: false, posao: null, ...modeli },
  };
}

describe("sistem", () => {
  test("megabytes", () => {
    expect(megabytes(150_000_000)).toBe("150 MB");
    expect(megabytes(1_500_000_000)).toBe("1,5 GB");
    expect(megabytes(400_000)).toBe("0,4 MB");
  });
  test("admin shows nothing", () => {
    expect(modelsView({ nacin: "admin", verzija: "0.1.0", izmjene: [], modeli: null, program: null })).toEqual({ kind: "nista" });
  });
  test("first download", () => {
    expect(modelsView(info({}))).toEqual({ kind: "prvi", size: "150 MB" });
  });
  test("download in progress and error", () => {
    expect(modelsView(info({ posao: job("radi", 0.25) }))).toEqual({ kind: "preuzima", progress: 0.25 });
    expect(modelsView(info({ posao: job("ceka") }))).toEqual({ kind: "preuzima", progress: 0 });
    expect(modelsView(info({ posao: job("greska", 0, "Nema veze") }))).toEqual({ kind: "greska", message: "Nema veze", size: "150 MB" });
  });
  test("ready, update, needs new program, offline", () => {
    expect(modelsView(info({ spremno: true, azurno: true, verzija: "2026.12.06", za_preuzimanje: 0 }))).toEqual({ kind: "nista" });
    expect(modelsView(info({ spremno: true, verzija: "2026.12.01", za_preuzimanje: 5_000_000 })))
      .toEqual({ kind: "novi", version: "2026.12.06", size: "5 MB" });
    expect(modelsView(info({ spremno: true, verzija: "2026.12.01", treba_novi_program: true }))).toEqual({ kind: "nista" });
    expect(modelsView(info({ dostupna: null, za_preuzimanje: 0 }))).toEqual({ kind: "offline" });
  });
  test("program view", () => {
    expect(programView(info(null))).toEqual({ kind: "nista" });
    const p = { verzija: "0.2.0", napomene: "Brže.", velicina: 900_000_000, preuzeto: false, posao: null };
    expect(programView(info(null, p))).toEqual({ kind: "nova", version: "0.2.0", notes: "Brže.", size: "900 MB" });
    expect(programView(info(null, { ...p, posao: { ...job("radi", 0.5), kind: "program" } })))
      .toEqual({ kind: "preuzima", version: "0.2.0", progress: 0.5 });
    expect(programView(info(null, { ...p, preuzeto: true }))).toEqual({ kind: "spremna", version: "0.2.0", notes: "Brže." });
    expect(programView(info(null, { ...p, posao: { ...job("greska", 0, "pad"), kind: "program" } })))
      .toEqual({ kind: "greska", version: "0.2.0", message: "pad", size: "900 MB" });
  });
  test("poll faster while downloading", () => {
    expect(sistemPoll(info({ posao: job("radi") }))).toBe(1000);
    expect(sistemPoll(info({}))).toBe(60000);
    expect(sistemPoll(null)).toBe(5000);
  });
});
