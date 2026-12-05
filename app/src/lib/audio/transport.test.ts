import { describe, expect, it } from "vitest";
import { clock, loopTime } from "./transport";

describe("sat transporta", () => {
  it("brzina 50 % prelazi pola vremena", () => {
    expect(clock(0.5, 10, 4, 14)).toBe(6);
    expect(clock(1, 10, 4, 9)).toBe(4);
  });

  it("petlja vraća vrijeme na početak kao čvor (glava iza kraja ide za dužinu petlje)", () => {
    expect(loopTime(20.5, 10, 20)).toBeCloseTo(10.5);
    expect(loopTime(15, 10, 20)).toBe(15);
    expect(loopTime(5, null, 20)).toBe(5);
    expect(loopTime(31, 10, 20)).toBeCloseTo(11);
    expect(loopTime(25, 20, 20)).toBe(25);
  });
});
