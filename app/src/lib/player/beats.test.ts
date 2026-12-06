import { expect, test } from "vitest";
import { beatIndex, beatInBar, beatsUntil, dobe, downbeatPhase } from "./beats";

const beats = Array.from({ length: 16 }, (_, i) => i * 0.5); // 0, 0.5, … 7.5

test("beatIndex", () => {
  expect(beatIndex(beats, -1)).toBe(-1);
  expect(beatIndex(beats, 0)).toBe(0);
  expect(beatIndex(beats, 0.49)).toBe(1); // tolerancija 0,02 s
  expect(beatIndex(beats, 0.7)).toBe(1);
  expect(beatIndex(beats, 99)).toBe(15);
  expect(beatIndex([], 1)).toBe(-1);
});

test("downbeatPhase: promjene na indeksima 1, 5, 9 → faza 1", () => {
  expect(downbeatPhase(beats, [0.5, 2.5, 4.52])).toBe(1);
  expect(downbeatPhase(beats, [])).toBe(0);
  expect(downbeatPhase([], [1])).toBe(0);
  expect(downbeatPhase(beats, [0, 0.5])).toBe(0); // izjednačeno → manji ostatak
});

test("beatInBar", () => {
  expect(beatInBar(beats, 1, 0.5)).toBe(1);
  expect(beatInBar(beats, 1, 1.6)).toBe(3);
  expect(beatInBar(beats, 1, 0.2)).toBe(4); // indeks 0 je zadnja doba prethodnog takta
  expect(beatInBar(beats, 0, -1)).toBeNull();
});

test("beatsUntil i dobe", () => {
  expect(beatsUntil(beats, 1.1, 2.0)).toBe(2); // 1.5 i 2.0
  expect(beatsUntil(beats, 7.6, 9)).toBe(0);
  expect(beatsUntil([], 0, 1)).toBeNull();
  expect([1, 2, 4, 5, 11, 12, 21, 22].map(dobe)).toEqual(["1 dobu", "2 dobe", "4 dobe", "5 doba", "11 doba", "12 doba", "21 dobu", "22 dobe"]);
});
