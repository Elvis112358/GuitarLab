import { describe, expect, test } from "vitest";
import { formatWhen, notifView } from "./obavjestenja";

const n = (vrsta: string, podaci: Record<string, unknown>) => ({ id: 1, vrsta, podaci, procitano: false, vrijeme: "" });

describe("obavještenja", () => {
  test("tekst i link po vrsti", () => {
    expect(notifView(n("prijedlog", { verzija: 4, od: "Bojan" }))).toEqual({ tekst: "Novi prijedlog akorada: Bojan", link: "#/verzija/4" });
    expect(notifView(n("prijedlog_usvojen", { verzija: 4 })).tekst).toBe("Tvoj prijedlog je usvojen");
    expect(notifView(n("prijedlog_odbijen", { verzija: 4 })).tekst).toBe("Tvoj prijedlog je odbijen");
    expect(notifView(n("poziv", { verzija: 2, od: "Ana" }))).toEqual({ tekst: "Ana te poziva kao kolaboratora", link: "#/verzija/2" });
    expect(notifView(n("kolaborator_prihvatio", { verzija: 2, ko: "Bojan" })).tekst).toBe("Poziv je prihvaćen: Bojan");
    expect(notifView(n("glas", { za: "verzija", id: 3 }))).toEqual({ tekst: "Neko je glasao za tvoju verziju", link: "#/verzija/3" });
    expect(notifView(n("komentar", { verzija: 3, od: "Cica" })).tekst).toBe("Novi komentar: Cica");
    expect(notifView(n("nesto_novo", {}))).toEqual({ tekst: "Novo obavještenje", link: null });
  });

  test("link samo za broj verzije", () => {
    expect(notifView(n("prijedlog", { verzija: "javascript:alert(1)", od: "X" })).link).toBeNull();
  });
});

describe("formatWhen", () => {
  test("datum i vrijeme po našem (lokalno vrijeme), bez oslanjanja na jezik preglednika", () => {
    const d = new Date(2026, 11, 6, 9, 5);
    expect(formatWhen(d.toISOString())).toBe("6. 12. 2026. 09:05");
  });
  test("vrijeme servera bez oznake zone je UTC", () => {
    const d = new Date(Date.UTC(2026, 11, 6, 10, 25));
    const two = (x: number) => String(x).padStart(2, "0");
    expect(formatWhen("2026-12-06T10:25:00.123456")).toBe(
      `${d.getDate()}. ${d.getMonth() + 1}. ${d.getFullYear()}. ${two(d.getHours())}:${two(d.getMinutes())}`);
  });
  test("neispravan datum ostaje prazan", () => {
    expect(formatWhen("nije datum")).toBe("");
  });
});
