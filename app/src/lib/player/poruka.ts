// Poruka kad je program sam popravio oštećena vremena riječi (tools/rijeci.py; tekstovi s platna, ploča
// „Vremena riječi: poruka kad je vraćena zadnja dobra verzija“, spec 2026-12-10-rijeci-arhiva).
import type { WordsNotice } from "../types";

const END = " Oštećeni fajl je sačuvan u arhivi pjesme.";

type Form = "one" | "few" | "many";

function form(n: number): Form {
  const d = n % 10, h = n % 100;
  if (d === 1 && h !== 11) return "one";
  if (d >= 2 && d <= 4 && (h < 12 || h > 14)) return "few";
  return "many";
}

const RESTORED: Record<Form, string> = { one: "je vraćena", few: "su vraćene", many: "je vraćeno" };
const ESTIMATED: Record<Form, string> = { one: "se procjenjuje", few: "se procjenjuju", many: "se procjenjuje" };

/** „2026-12-10T18:40:00“ → „10.12. u 18:40“ (lokalno vrijeme iz imena arhive, bez vremenske zone). */
function date(iso: string | null): string | null {
  const m = iso?.match(/^\d{4}-(\d{2})-(\d{2})T(\d{2}):(\d{2})/);
  return m ? `${Number(m[2])}.${Number(m[1])}. u ${m[3]}:${m[4]}` : null;
}

export function noticeText(n: WordsNotice): string {
  const when = date(n.verzija);
  if (n.vrsta === "fajl") return `Vremena riječi su bila oštećena, pa je vraćena verzija od ${when}.${END}`;
  if (n.vrsta === "nema") return `Vremena riječi su oštećena, a starija verzija ne postoji, pa se tekst procjenjuje iz akorada.${END}`;
  const total = n.vraceno + n.procjena;
  const head = total === 1 ? "Za 1 riječ vrijeme nije bilo ispravno" : `Za ${total} ${form(total) === "one" ? "riječ" : "riječi"} vremena nisu bila ispravna`;
  const parts: string[] = [];
  if (n.vraceno) parts.push(`${n.vraceno} ${RESTORED[form(n.vraceno)]}${when ? ` iz verzije od ${when}` : ""}`);
  if (n.procjena) parts.push(`${n.procjena} ${ESTIMATED[form(n.procjena)]} iz akorada`);
  return `${head}: ${parts.join(", a ")}.${END}`;
}

export const noticeIcon = (n: WordsNotice): "history" | "info" => (n.vrsta === "nema" ? "info" : "history");
