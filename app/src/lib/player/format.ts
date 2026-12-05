/** 72.4 → "1:12" */
export function mmss(t: number): string {
  const s = Math.max(0, Math.floor(t));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** 1.43 → "1,4 s" */
export const secs = (t: number) => `${Math.max(0, t).toFixed(1).replace(".", ",")} s`;
