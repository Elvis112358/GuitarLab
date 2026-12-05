// Poruke i transpozicija oznaka na stranici pregleda (preneseno iz starog pregleda akorada, isto ponašanje).

/** Broj s imenicom: 1 akord, 2–4 akorda, 5 akorada (11–14 kao 5). */
export function plural(n: number, one: string, few: string, many: string): string {
  const d = n % 10, h = n % 100;
  if (d === 1 && h !== 11) return `${n} ${one}`;
  return `${n} ${d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many}`;
}

/** Oblik po broju: 1 (i 21…), 2–4 (bez 12–14), ostalo. */
function form(n: number, one: string, few: string, many: string): string {
  const d = n % 10, h = n % 100;
  return d === 1 && h !== 11 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many;
}

export interface ChartChange { op: "promijenjen" | "dodan" | "izbrisan"; c: string | null; old: string | null; line: number }
export interface CheckResult { error?: string; line?: number; changes?: ChartChange[]; empty?: number[] }
export interface Message { kind: "ok" | "warn" | "err"; text: string; line?: number }

/** Poruka provjere editora (odgovor review/chart/check) dok se kuca. */
export function checkMessage(res: CheckResult): Message {
  if (res.error) return { kind: "err", text: res.error, line: res.line };
  const empty = res.empty || [];
  const slots = empty.length
    ? ` · nepopunjeno ${plural(empty.length, "mjesto", "mjesta", "mjesta")} za stih (${empty.length === 1 ? "red" : "redovi"} ${
        empty.slice(0, 8).join(", ")}${empty.length > 8 ? ", …" : ""})`
    : "";
  const ch = res.changes || [];
  if (!ch.length) return { kind: "ok", text: `Akordi isti kao na traci ✓${slots}` };
  const one = (x: ChartChange) => x.op === "promijenjen" ? `red ${x.line}: ${x.old} → ${x.c}`
    : x.op === "dodan" ? `red ${x.line}: dodan ${x.c}` : `red ${x.line}: izbrisan ${x.old}`;
  const shown = ch.slice(0, 6).map(one).join(" · ");
  const more = ch.length > 6 ? ` … i još ${ch.length - 6}` : "";
  return { kind: "warn", text: `Na traci bi se promijenilo ${plural(ch.length, "akord", "akorda", "akorada")}: ${shown}${more}${slots}` };
}

export interface FillReport { prepoznato: number; popunjeno: number; prazno: number; visak: string[]; podijeljeno?: number }

/** Poruka nakon rasporeda zalijepljenog teksta (odgovor review/chart/fill). */
export function fillMessage(r: FillReport): string {
  const empty = r.prazno ? `prazno ostalo ${plural(r.prazno, "mjesto", "mjesta", "mjesta")}` : "";
  if (!r.popunjeno) return `Nijedan novi stih nije upisan${empty ? ", " + empty : ""}.`;
  const parts: string[] = [];
  if (r.prepoznato) parts.push(`${form(r.prepoznato, "prepoznat", "prepoznata", "prepoznato")} ${r.prepoznato} ${
    form(r.prepoznato, "postojeći stih", "postojeća stiha", "postojećih stihova")}`);
  parts.push(`${form(r.popunjeno, "upisan", "upisana", "upisano")} ${r.popunjeno} ${form(r.popunjeno, "novi", "nova", "novih")}`);
  if (empty) parts.push(empty);
  let text = parts.join(", ") + ".";
  text = text[0].toUpperCase() + text.slice(1);
  if (r.podijeljeno) text += ` Redovi s više stihova podijeljeni na stihove: ${r.podijeljeno}.`;
  const left = (r.visak || []).length;
  if (left) text += ` Bez mjesta ${form(left, "je ostao", "su ostala", "je ostalo")} ${plural(left, "stih", "stiha", "stihova")} (vidi ispod).`;
  return text + " Pregledaj pa Primijeni.";
}

export interface SectionReport { naziv: string; prazno?: number; visak?: string[] }

/** Poruka uz prijedlog iz trake (solo ili pomjerena granica dijela). */
export function sectionMessage(r: SectionReport): string {
  let text = `Prijedlog: „${r.naziv}“, stihovi su pomjereni`;
  if (r.prazno) text += `, prazno ostalo ${plural(r.prazno, "mjesto", "mjesta", "mjesta")}`;
  text += ".";
  const left = (r.visak || []).length;
  if (left) text += ` Bez mjesta ${form(left, "je ostao", "su ostala", "je ostalo")} ${plural(left, "stih", "stiha", "stihova")} (vidi ispod).`;
  return text + " Pregledaj pa Primijeni.";
}

// Transpozicija oznake kao engine/align.py transpose_label (povisilice, H = B).
const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const FLAT: Record<string, string> = { Db: "C#", Eb: "D#", Gb: "F#", Ab: "G#", Bb: "A#", Cb: "B", Fb: "E", "E#": "F", "B#": "C" };
const pc = (l: string, acc: string) => { const n = (l === "H" ? "B" : l) + acc; return NAMES.indexOf(FLAT[n] || n); };
const up = (i: number, semis: number) => NAMES[((i + semis) % 12 + 12) % 12];

export function transposeLabel(label: string, semis: number): string {
  if (label === "N" || label === "X") return label;
  const m = /^([A-H])([#b]?)(.*?)(?:\/([A-H])([#b]?))?$/.exec(label);
  if (!m) return label;
  return up(pc(m[1], m[2]), semis) + m[3] + (m[4] ? "/" + up(pc(m[4], m[5]), semis) : "");
}

/** Pomak teksta prema snimku u tonovima: +2 polutona = „+1 ton“, +1 = „+½ tona“. */
export function toneShiftLabel(semis: number): string {
  if (!semis) return "original";
  const n = Math.abs(semis), whole = Math.floor(n / 2), half = n % 2 ? "½" : "";
  const num = (whole || !half ? String(whole) : "") + half;
  const word = n === 2 || n === 3 ? "ton" : "tona";
  return (semis > 0 ? "+" : "−") + num + " " + word;
}

const SHIFTS = [-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6];

/** `transpose` u podacima: polutoni od teksta do snimka. Tekst prema snimku je obrnuto. */
export function textShift(transpose: number | null | undefined): number {
  return ((-(transpose || 0) + 5) % 12 + 12) % 12 - 5;
}

/** Opcije menija „Tekst prema snimku“; primjer je zadnji akord pjesme (najčešće tonika). */
export function shiftOptions(chords: { c: string }[]): { value: number; text: string }[] {
  const ref = [...chords].reverse().find((c) => c.c !== "X" && c.c !== "N")?.c;
  return SHIFTS.map((v) => ({ value: v, text: !ref ? toneShiftLabel(v)
    : v ? `${toneShiftLabel(v)} (${ref} → ${transposeLabel(ref, v)})` : `original (${ref})` }));
}
