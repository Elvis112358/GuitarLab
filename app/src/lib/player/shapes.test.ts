import { describe, expect, it } from "vitest";
import { rootStrings, shapeFor } from "./shapes";

describe("hvatovi", () => {
  it("otvoreni i barre hvatovi", () => {
    expect(shapeFor("E")?.frets).toEqual([0, 2, 2, 1, 0, 0]);
    expect(shapeFor("Bm")?.frets).toEqual([null, 2, 4, 4, 3, 2]);
    expect(shapeFor("Bm")?.barre).toBe(2);
    expect(shapeFor("F#")?.frets).toEqual([2, 4, 4, 3, 2, 2]);
    expect(shapeFor("E")?.barre).toBeNull();
    expect(shapeFor("Gm")?.frets).toEqual([3, 5, 5, 3, 3, 3]);
    expect(shapeFor("A#")?.frets).toEqual([null, 1, 3, 3, 3, 1]);
    expect(shapeFor("Bb")).toEqual(shapeFor("A#"));
  });

  it("H = B, bas iza / ne mijenja hvat, nepoznato je null", () => {
    expect(shapeFor("H7")).toEqual(shapeFor("B7"));
    expect(shapeFor("B7")?.frets).toEqual([null, 2, 1, 2, 0, 2]);
    expect(shapeFor("D/F#")).toEqual(shapeFor("D"));
    expect(shapeFor("Esus4")).toBeNull();
    expect(shapeFor("Cdim")).toBeNull();
    expect(shapeFor("")).toBeNull();
  });

  it("početni prag prikaza: 1 dok hvat stane u 5 pragova", () => {
    expect(shapeFor("Bm")?.base).toBe(1);
    expect(shapeFor("C#m")?.base).toBe(4);
  });

  it("žice na kojima je korijen", () => {
    expect(rootStrings("Bm")).toEqual([false, true, false, true, false, false]);
    expect(rootStrings("Esus4")).toEqual([]);
  });
});
