// Stanje miksera: jačina po traci, solo, mute i preseti (Karaoke, Backing track).
// guitar_a / guitar_b su stereo gitare (lijevo, desno); mikser prikazuje gitarske trake izabranog izvora gitara.
// vocals_lead / vocals_back: glavni i prateći vokal; program ih šalje umjesto vocals kad postoje oba.
export const TRACKS = ["guitar", "guitar_a", "guitar_b", "vocals", "vocals_lead", "vocals_back", "bass", "drums", "piano", "other"] as const;
export type Track = string;
export const isGuitar = (t: Track): boolean => t === "guitar" || t.startsWith("guitar_");
export const isVocal = (t: Track): boolean => t === "vocals" || t.startsWith("vocals_");
export type Preset = "sve" | "karaoke" | "backing";

export interface MixState {
  volume: Partial<Record<Track, number>>;
  solo: Set<Track>;
  mute: Set<Track>;
  preset: Preset | null;
}

const SILENT: Record<Preset, (t: Track) => boolean> = { sve: () => false, karaoke: isVocal, backing: isGuitar };

export function preset(name: Preset, tracks: readonly Track[]): MixState {
  const volume: Partial<Record<Track, number>> = {};
  for (const t of tracks) volume[t] = SILENT[name](t) ? 0 : 1;
  return { volume, solo: new Set(), mute: new Set(), preset: name };
}

/** Jačine traka u mikseru; trake iz all koje mikser ne prikazuje (gitare drugog izvora) su utišane.
 *  Solo i mute važe samo za trake koje se vide, da solo skrivene trake ne utiša sve. */
export function gains(m: MixState, tracks: readonly Track[], all: readonly Track[] = tracks): Record<Track, number> {
  const out = {} as Record<Track, number>;
  for (const t of all) out[t] = 0;
  const solo = [...m.solo].filter((t) => tracks.includes(t));
  for (const t of tracks) {
    const v = m.volume[t] ?? 1;
    out[t] = m.mute.has(t) || (solo.length > 0 && !solo.includes(t)) ? 0 : v;
  }
  return out;
}

/** Mikser za nove trake (promjena izvora gitara): preset se primijeni ponovo, a solo i mute skrivenih traka se brišu. */
export function fitMix(m: MixState, tracks: readonly Track[]): MixState {
  if (m.preset) return preset(m.preset, tracks);
  const keep = (s: Set<Track>) => new Set([...s].filter((t) => tracks.includes(t)));
  return { volume: { ...m.volume }, solo: keep(m.solo), mute: keep(m.mute), preset: null };
}

export function setVolume(m: MixState, t: Track, v: number): MixState {
  return { volume: { ...m.volume, [t]: Math.min(1, Math.max(0, v)) }, solo: new Set(m.solo), mute: new Set(m.mute), preset: null };
}

const key = (id: string) => `gl.mix.${id}`;

export function save(id: string, m: MixState, storage: Storage = localStorage): void {
  storage.setItem(key(id), JSON.stringify({ volume: m.volume, solo: [...m.solo], mute: [...m.mute], preset: m.preset }));
}

export function load(id: string, tracks: readonly Track[], storage: Storage = localStorage): MixState {
  const fresh = preset("sve", tracks);
  let raw: unknown;
  try {
    raw = JSON.parse(storage.getItem(key(id)) ?? "null");
  } catch {
    return fresh;
  }
  if (!raw || typeof raw !== "object") return fresh;
  const r = raw as { volume?: Record<string, unknown>; solo?: unknown; mute?: unknown; preset?: unknown };
  const known = (x: unknown): x is Track => typeof x === "string" && (tracks as readonly string[]).includes(x);
  for (const t of tracks) {
    const v = r.volume?.[t];
    if (typeof v === "number" && v >= 0 && v <= 1) fresh.volume[t] = v;
  }
  fresh.solo = new Set(Array.isArray(r.solo) ? r.solo.filter(known) : []);
  fresh.mute = new Set(Array.isArray(r.mute) ? r.mute.filter(known) : []);
  fresh.preset = r.preset === "sve" || r.preset === "karaoke" || r.preset === "backing" ? r.preset : null;
  return fresh;
}
