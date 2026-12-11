import { describe, expect, it } from "vitest";
import { fitMix, gains, load, preset, save, setVolume, TRACKS, type Track } from "./mixer";

const all: Track[] = [...TRACKS];

function memStorage(): Storage {
  const m = new Map<string, string>();
  return {
    get length() { return m.size; },
    clear: () => m.clear(),
    getItem: (k) => m.get(k) ?? null,
    key: (i) => [...m.keys()][i] ?? null,
    removeItem: (k) => void m.delete(k),
    setItem: (k, v) => void m.set(k, String(v)),
  };
}

describe("mikser", () => {
  it("karaoke utišava vokal", () => {
    const g = gains(preset("karaoke", all), all);
    expect(g.vocals).toBe(0);
    expect(g.guitar).toBe(1);
    expect(g.bass).toBe(1);
  });

  it("backing track utišava gitaru", () => {
    const g = gains(preset("backing", all), all);
    expect(g.guitar).toBe(0);
    expect(g.vocals).toBe(1);
  });

  it("solo bas: svira samo bas, svojom jačinom", () => {
    const m = setVolume(preset("sve", all), "bass", 0.6);
    m.solo.add("bass");
    const g = gains(m, all);
    expect(g.bass).toBe(0.6);
    for (const t of all.filter((t) => t !== "bass")) expect(g[t]).toBe(0);
  });

  it("solo i mute iste trake daju 0", () => {
    const m = preset("sve", all);
    m.solo.add("bass");
    m.mute.add("bass");
    expect(gains(m, all).bass).toBe(0);
  });

  it("setVolume briše preset i ne mijenja staro stanje", () => {
    const k = preset("karaoke", all);
    const m = setVolume(k, "drums", 0.3);
    expect(m.preset).toBeNull();
    expect(m.volume.drums).toBe(0.3);
    expect(k.volume.drums).toBe(1);
    expect(k.preset).toBe("karaoke");
  });

  it("load ignoriše nepoznate trake i vraća spremljeno", () => {
    const st = memStorage();
    const m = setVolume(preset("sve", all), "guitar", 0.4);
    m.mute.add("drums");
    save("training:X", m, st);
    st.setItem("gl.mix.training:Y", JSON.stringify({ volume: { kazoo: 0.2, bass: 0.5 }, solo: ["kazoo"], mute: [], preset: null }));
    const a = load("training:X", all, st);
    expect(a.volume.guitar).toBe(0.4);
    expect([...a.mute]).toEqual(["drums"]);
    const b = load("training:Y", ["guitar", "bass"], st);
    expect(b.volume).toEqual({ guitar: 1, bass: 0.5 });
    expect(b.solo.size).toBe(0);
    expect(load("nema", all, st).preset).toBe("sve");
    st.setItem("gl.mix.lose", "{nije json");
    expect(load("lose", all, st).preset).toBe("sve");
  });
});

it("Backing utiša sve gitarske trake, i stereo gitare", () => {
  const m = preset("backing", ["guitar_a", "guitar_b", "vocals"]);
  expect(m.volume).toEqual({ guitar_a: 0, guitar_b: 0, vocals: 1 });
});

it("skrivene gitarske trake su utišane", () => {
  const g = gains(preset("sve", ["guitar_a", "guitar_b", "vocals"]), ["guitar_a", "guitar_b", "vocals"], ["guitar", "guitar_a", "guitar_b", "vocals"]);
  expect(g).toEqual({ guitar: 0, guitar_a: 1, guitar_b: 1, vocals: 1 });
});


it("pri promjeni izvora preset se primijeni na nove trake", () => {
  const m = preset("backing", ["guitar_a", "guitar_b", "vocals"]);
  expect(fitMix(m, ["guitar", "vocals"]).volume).toEqual({ guitar: 0, vocals: 1 });
});

it("solo i mute skrivene trake se brišu, pa nova izvor ne ostaje nijem", () => {
  const m = { ...preset("sve", ["guitar", "vocals"]), solo: new Set(["guitar"]), mute: new Set(["guitar"]), preset: null };
  const f = fitMix(m, ["guitar_a", "guitar_b", "vocals"]);
  expect([...f.solo]).toEqual([]);
  expect([...f.mute]).toEqual([]);
  expect(gains(f, ["guitar_a", "guitar_b", "vocals"], ["guitar", "guitar_a", "guitar_b", "vocals"]))
    .toEqual({ guitar: 0, guitar_a: 1, guitar_b: 1, vocals: 1 });
});

it("solo trake koja se ne vidi ne utišava sve (stari zapamćen mikser)", () => {
  const m = { ...preset("sve", ["guitar_a", "vocals"]), solo: new Set(["guitar"]), preset: null };
  expect(gains(m, ["guitar_a", "vocals"], ["guitar", "guitar_a", "vocals"])).toEqual({ guitar: 0, guitar_a: 1, vocals: 1 });
});

it("Karaoke utiša glavni i prateći vokal", () => {
  const m = preset("karaoke", ["vocals_lead", "vocals_back", "bass"]);
  expect(m.volume).toEqual({ vocals_lead: 0, vocals_back: 0, bass: 1 });
  expect(TRACKS).toContain("vocals_lead");
  expect(TRACKS).toContain("vocals_back");
});

it("stari mikser s trakom vocals se učita bez nje kad su tu glavni i prateći vokal", () => {
  const st = memStorage();
  st.setItem("gl.mix.p", JSON.stringify({ volume: { vocals: 0.2, bass: 0.5 }, solo: ["vocals"], mute: ["vocals"], preset: null }));
  const m = load("p", ["vocals_lead", "vocals_back", "bass"], st);
  expect(m.solo.size).toBe(0);
  expect(m.mute.size).toBe(0);
  expect(m.volume).toEqual({ vocals_lead: 1, vocals_back: 1, bass: 0.5 });
});
