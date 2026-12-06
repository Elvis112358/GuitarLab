import { describe, expect, it, test } from "vitest";
import { connectUrl, nalogLabel, objavaText, izvjestajGrupe, potvrdjeneLabel, youtubeId } from "./nalog";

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

describe("youtubeId", () => {
  it("prepoznaje uobičajene oblike linka kao program", () => {
    for (const url of ["https://youtu.be/dQw4w9WgXcQ?si=x", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=3",
      "https://m.youtube.com/shorts/dQw4w9WgXcQ", "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
      " https://www.youtube.com/embed/dQw4w9WgXcQ "])
      expect(youtubeId(url)).toBe("dQw4w9WgXcQ");
  });
  it("odbija liste, druge sajtove, http i pogrešan ID", () => {
    for (const url of ["https://www.youtube.com/playlist?list=PL1", "https://example.com/watch?v=dQw4w9WgXcQ",
      "http://youtu.be/dQw4w9WgXcQ", "https://youtu.be/dQw4w9WgXcQx", "nije link", ""])
      expect(youtubeId(url)).toBeNull();
  });
});

describe("izvjestajGrupe", () => {
  it("prazne grupe izostavlja, greške nose poruku", () => {
    expect(izvjestajGrupe({ objavljeno: ["Smak - Ljudi nije fer"], azurirano: [], bez_izmjena: ["A - B"], bez_linka: [],
      novija_na_serveru: ["C - D"], greske: [{ pjesma: "E - F", poruka: "Pjesma još nema akorda" }] })).toEqual([
      { naslov: "Objavljeno", pjesme: ["Smak - Ljudi nije fer"] },
      { naslov: "Na serveru je novija revizija (nije pregaženo)", pjesme: ["C - D"] },
      { naslov: "Greške", pjesme: ["E - F: Pjesma još nema akorda"] },
      { naslov: "Bez izmjena", pjesme: ["A - B"] },
    ]);
  });
  it("potvrdjeneLabel broji ono što čeka", () => {
    expect(potvrdjeneLabel({ nove: 2, za_azuriranje: 1, bez_linka: 3, prijavljen: true })).toBe("Objavi potvrđene (3)");
    expect(potvrdjeneLabel({ nove: 0, za_azuriranje: 0, bez_linka: 3, prijavljen: true })).toBe("Čeka YouTube link (3)");
    expect(potvrdjeneLabel({ nove: 0, za_azuriranje: 0, bez_linka: 0, prijavljen: true })).toBe("Potvrđene su objavljene");
  });
});
