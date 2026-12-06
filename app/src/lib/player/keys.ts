// Tipke playera bez DOM-a: šta razmaknica i Esc rade, prema tome gdje je fokus i je li Fokus mod otvoren.
export interface KeyIn { key: string; code: string; repeat: boolean }
export interface KeyTarget { inInput: boolean; onButton: boolean; onPause: boolean }

export function keyAction(k: KeyIn, t: KeyTarget, focus: boolean): "toggle" | "stop" | null {
  if (t.inInput) return null;
  if (focus && k.key === "Escape") return "stop";
  if (k.code !== "Space" || k.repeat) return null;
  // dugme sa fokusom samo obradi razmaknicu (jedan klik), da pauza ne ide dva puta. U Fokusu natpis obećava
  // „Razmaknica: pauza“, pa ostala dugmad (sloj, zum) tu ne preuzimaju razmaknicu; dugme za pauzu je klikne samo.
  if (focus) return t.onPause ? null : "toggle";
  return t.onButton ? null : "toggle";
}
