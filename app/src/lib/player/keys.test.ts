import { expect, test } from "vitest";
import { keyAction } from "./keys";

const space = { key: " ", code: "Space", repeat: false };
const esc = { key: "Escape", code: "Escape", repeat: false };
const on = (o: Partial<{ inInput: boolean; onButton: boolean; onPause: boolean }> = {}) =>
  ({ inInput: false, onButton: false, onPause: false, ...o });

test("puni player: razmaknica pauzira, osim na dugmetu (dugme samo obradi klik)", () => {
  expect(keyAction(space, on(), false)).toBe("toggle");
  expect(keyAction(space, on({ onButton: true }), false)).toBeNull();
  expect(keyAction({ ...space, repeat: true }, on(), false)).toBeNull();
  expect(keyAction(esc, on(), false)).toBeNull();
});

test("Fokus: razmaknica pauzira i kad je fokus na drugom dugmetu (npr. Bas ili Približi)", () => {
  expect(keyAction(space, on({ onButton: true }), true)).toBe("toggle");
  expect(keyAction(space, on(), true)).toBe("toggle");
  // dugme za pauzu samo klikne, da pauza ne ide dva puta
  expect(keyAction(space, on({ onButton: true, onPause: true }), true)).toBeNull();
  expect(keyAction(esc, on({ onButton: true }), true)).toBe("stop");
});

test("u polju za unos tipke ne rade ništa", () => {
  expect(keyAction(space, on({ inInput: true }), true)).toBeNull();
  expect(keyAction(esc, on({ inInput: true }), true)).toBeNull();
});
