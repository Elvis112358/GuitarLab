import { describe, expect, it, test } from "vitest";
import { connectUrl, nalogLabel, objavaText, youtubeId } from "./nalog";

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
