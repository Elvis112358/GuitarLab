// Doba u taktu iz udaraca analize. Analiza ne zna koji je udarac prvi u taktu, pa se to procjenjuje iz promjena
// akorada (najčešće padaju na prvu dobu). Pretpostavka je 4/4; pravi model za prvu dobu (madmom) zamjenjuje
// downbeatPhase, ostatak ostaje isti.
const PER_BAR = 4;
const TOL = 0.02;

/** Indeks zadnjeg udarca ≤ t (uz malu toleranciju), −1 prije prvog. */
export function beatIndex(beats: number[], t: number): number {
  let lo = 0, hi = beats.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (beats[mid] <= t + TOL) { ans = mid; lo = mid + 1; } else hi = mid - 1;
  }
  return ans;
}

function nearest(beats: number[], t: number): number {
  const i = beatIndex(beats, t);
  if (i < 0) return 0;
  if (i + 1 < beats.length && beats[i + 1] - t < t - beats[i]) return i + 1;
  return i;
}

export function downbeatPhase(beats: number[], changes: number[]): number {
  if (!beats.length || !changes.length) return 0;
  const count = new Array(PER_BAR).fill(0);
  for (const c of changes) count[nearest(beats, c) % PER_BAR] += 1;
  let best = 0;
  for (let r = 1; r < PER_BAR; r++) if (count[r] > count[best]) best = r;
  return best;
}

export function beatInBar(beats: number[], phase: number, t: number): number | null {
  const i = beatIndex(beats, t);
  if (i < 0) return null;
  return ((((i - phase) % PER_BAR) + PER_BAR) % PER_BAR) + 1;
}

/** Broj udaraca u (t, target]; null bez udaraca. */
export function beatsUntil(beats: number[], t: number, target: number): number | null {
  if (!beats.length) return null;
  return beats.filter((b) => b > t && b <= target + 0.05).length;
}

export function dobe(n: number): string {
  const d = n % 10, h = n % 100;
  if (d === 1 && h !== 11) return `${n} dobu`;
  if (d >= 2 && d <= 4 && (h < 12 || h > 14)) return `${n} dobe`;
  return `${n} doba`;
}
