import { describe, expect, test } from "vitest";
import { connectUrl, nalogLabel, objavaText } from "./nalog";

describe("nalog", () => {
  test("connectUrl vodi na web stranicu za povezivanje, s portom programa", () => {
    expect(connectUrl("https://guitarlab.example/", "47800")).toBe("https://guitarlab.example/#/povezi-program?port=47800");
  });

  test("nalogLabel", () => {
    expect(nalogLabel({ server: null, prijavljen: false, web: null })).toBeNull();
    expect(nalogLabel({ server: "https://s", prijavljen: false, web: "https://w" })).toBe("Poveži nalog");
    expect(nalogLabel({ server: "https://s", prijavljen: true, ime: "Ana", email: "a@x", web: "https://w" })).toBe("Ana");
    expect(nalogLabel({ server: "https://s", prijavljen: true, ime: "", email: "a@x", web: null })).toBe("a@x");
  });

  test("objavaText", () => {
    expect(objavaText({ version_id: null })).toBe("Nije objavljeno");
    expect(objavaText({ version_id: 7, revizija: 3, url: null })).toBe("Objavljeno · revizija 3");
  });
});
