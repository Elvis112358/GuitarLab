// Reprodukcija više traka u isto vrijeme: AudioBuffer → Signalsmith Stretch → Gain → izlaz.
// Čvor treba jedan (nepovezan) ulaz: worklet biblioteke čita inputList[0].
// Svi čvorovi dobijaju isti schedule s istim `output` vremenom, pa trake ostaju sinhrone;
// brzina se mijenja bez promjene visine tona, a petlju A–B radi sam čvor (bez skoka iz timera).
import SignalsmithStretch, { type StretchNode } from "signalsmith-stretch";

/** Vrijeme u pjesmi: od `offset` krenulo u `startedAt` (vrijeme AudioContexta) brzinom `rate`. */
export function clock(rate: number, startedAt: number, offset: number, now: number): number {
  return offset + Math.max(0, now - startedAt) * rate;
}

/** Kao čvor: kad glava pređe kraj petlje, vraća se za dužinu petlje (i kad je krenula ispred A). */
export function loopTime(t: number, a: number | null, b: number | null): number {
  if (a === null || b === null || b <= a || t < b) return t;
  return a + ((t - b) % (b - a));
}

const LEAD = 0.08; // s: čvor kompenzuje svoju latenciju ako dobije promjenu malo unaprijed

interface Lane { node: StretchNode; gain: GainNode }

export class Transport {
  readonly ctx: AudioContext;
  duration = 0;
  playing = false;
  rate = 1;
  loopA: number | null = null;
  loopB: number | null = null;
  onend: (() => void) | null = null;
  private lanes = new Map<string, Lane>();
  private startedAt = 0;
  private offset = 0;
  private timer: ReturnType<typeof setInterval> | null = null;

  constructor(ctx: AudioContext = new AudioContext()) {
    this.ctx = ctx;
  }

  get tracks(): string[] {
    return [...this.lanes.keys()];
  }

  /** Učita i dekodira trake; `onProgress(gotovo, ukupno)` poslije svake. */
  async load(urls: Record<string, string>, onProgress?: (done: number, total: number) => void): Promise<void> {
    this.dispose();
    const names = Object.keys(urls);
    let done = 0;
    const decoded = await Promise.all(names.map(async (name) => {
      const r = await fetch(urls[name]);
      if (!r.ok) throw new Error(`Traka ${name}: ${r.status}`);
      const buf = await this.ctx.decodeAudioData(await r.arrayBuffer());
      onProgress?.(++done, names.length);
      return [name, buf] as const;
    }));
    for (const [name, buf] of decoded) {
      const channels = Math.min(2, buf.numberOfChannels);
      const node = await SignalsmithStretch(this.ctx, { numberOfInputs: 1, numberOfOutputs: 1, outputChannelCount: [channels] });
      await node.addBuffers(Array.from({ length: channels }, (_, c) => buf.getChannelData(c)));
      const gain = this.ctx.createGain();
      node.connect(gain).connect(this.ctx.destination);
      this.lanes.set(name, { node, gain });
      this.duration = Math.max(this.duration, buf.duration);
    }
  }

  time(): number {
    if (!this.playing) return this.offset;
    const t = loopTime(clock(this.rate, this.startedAt, this.offset, this.ctx.currentTime), this.loopA, this.loopB);
    return Math.min(t, this.duration);
  }

  private schedule(active: boolean, input: number): void {
    const output = this.ctx.currentTime + LEAD;
    const loop = this.loopA !== null && this.loopB !== null && this.loopB > this.loopA
      ? { loopStart: this.loopA, loopEnd: this.loopB } : { loopStart: 0, loopEnd: 0 };
    for (const { node } of this.lanes.values()) node.schedule({ output, active, input, rate: this.rate, ...loop });
    this.startedAt = output;
    this.offset = input;
  }

  async play(): Promise<void> {
    if (this.playing || !this.lanes.size) return;
    if (this.ctx.state !== "running") await this.ctx.resume();
    if (this.offset >= this.duration) this.offset = this.loopA ?? 0;
    this.schedule(true, this.offset);
    this.playing = true;
    this.timer = setInterval(() => this.watchEnd(), 100);
  }

  pause(): void {
    if (!this.playing) return;
    const t = this.time();
    this.schedule(false, t);
    this.playing = false;
    this.offset = t;
    this.stopTimer();
  }

  seek(t: number): void {
    const to = Math.min(Math.max(0, t), this.duration);
    if (this.playing) this.schedule(true, to);
    else this.offset = to;
  }

  setRate(rate: 0.5 | 0.75 | 1): void {
    const t = this.time();
    this.rate = rate;
    if (this.playing) this.schedule(true, t);
  }

  setLoop(a: number | null, b: number | null): void {
    const t = this.time();
    this.loopA = a;
    this.loopB = b;
    const active = a !== null && b !== null && b > a;
    // Glava iza kraja petlje bi se vraćala korak po korak: skoči odmah na A.
    const to = active && t >= b! ? a! : t;
    if (this.playing) this.schedule(true, to);
    else this.offset = to;
  }

  setGains(g: Record<string, number>): void {
    for (const [name, { gain }] of this.lanes) {
      const v = g[name];
      if (typeof v === "number") gain.gain.setTargetAtTime(v, this.ctx.currentTime, 0.015);
    }
  }

  private watchEnd(): void {
    if (this.playing && this.loopB === null && this.time() >= this.duration) {
      this.pause();
      this.offset = this.duration;
      this.onend?.();
    }
  }

  private stopTimer(): void {
    if (this.timer !== null) clearInterval(this.timer);
    this.timer = null;
  }

  dispose(): void {
    this.stopTimer();
    for (const { node, gain } of this.lanes.values()) {
      node.stop();
      node.disconnect();
      gain.disconnect();
    }
    this.lanes.clear();
    this.playing = false;
    this.duration = 0;
    this.offset = 0;
  }
}
