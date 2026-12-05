// Logika granica akorada za stranicu za pregled (tools/pregled.html).
// Akordi su niz {c, s, e, sec, flag, confirmed} bez rupa: kraj jednog je početak sljedećeg.
// Testovi: tests/js/pregled.test.js (pokreće ih pytest preko tests/test_pregled_js.py).
const GL = (() => {
  const MIN = 0.1;   // s, najkraći akord kad kucanje gura susjede
  const GAP = 0.05;  // s, strelice ne smiju preći susjeda
  const r = v => Math.round(v * 1000) / 1000;
  const outside = (s, e) => ({c: "X", s, e, sec: -1, flag: false, confirmed: true});

  // Početak akorda i (= kraj akorda i-1), samo unutar susjeda (strelice).
  function setBoundary(ch, i, t) {
    if (i <= 0 || i >= ch.length) return false;
    const prev = ch[i - 1], cur = ch[i];
    if (t <= prev.s + GAP || t >= cur.e - GAP) return false;
    prev.e = cur.s = r(t);
    return true;
  }

  // Kao setBoundary, ali gura sljedeće (ili povlači prethodne) akorde na najmanje MIN;
  // početak pjesme i kraj zadnjeg akorda ostaju. Za kucanje kad je poravnanje daleko.
  function pushBoundary(ch, i, t) {
    const n = ch.length;
    if (i <= 0 || i >= n) return false;
    t = r(t);
    if (t < ch[0].s + MIN * i - 1e-9 || t > ch[n - 1].e - MIN * (n - i) + 1e-9) return false;
    ch[i - 1].e = ch[i].s = t;
    for (let j = i; j < n - 1 && ch[j].e < ch[j].s + MIN - 1e-9; j++) ch[j].e = ch[j + 1].s = r(ch[j].s + MIN);
    for (let j = i - 1; j > 0 && ch[j].s > ch[j].e - MIN + 1e-9; j--) ch[j].s = ch[j - 1].e = r(ch[j].e - MIN);
    return true;
  }

  // Svirani uvod koji tekst ne bilježi: prvi akord iz teksta počinje u t, a prije je „van teksta“ (X).
  function setTextStart(ch, t) {
    t = r(t);
    const head = ch.length > 1 && ch[0].c === "X", first = ch[head ? 1 : 0], start = ch[0].s;
    if (t >= first.e - MIN) return false;
    if (t <= start + MIN) {
      if (head) ch.shift();
      ch[0].s = start;
    } else if (head) {
      ch[0].e = first.s = t;
    } else {
      ch.unshift(outside(start, t));
      first.s = t;
    }
    return true;
  }

  // Isto za kraj: zadnji akord iz teksta završava u t, a poslije je X.
  function setTextEnd(ch, t) {
    t = r(t);
    const n = ch.length, tail = n > 1 && ch[n - 1].c === "X", last = ch[tail ? n - 2 : n - 1], end = ch[n - 1].e;
    if (t <= last.s + MIN) return false;
    if (t >= end - MIN) {
      if (tail) ch.pop();
      ch[ch.length - 1].e = end;
    } else if (tail) {
      ch[n - 1].s = last.e = t;
    } else {
      ch.push(outside(t, end));
      last.e = t;
    }
    return true;
  }

  // Kucanje kreće od sljedeće granice iza mjesta reprodukcije.
  function tapStartIndex(ch, now) {
    const i = ch.findIndex(c => now < c.e);
    return i < 0 ? ch.length : Math.max(1, i + 1);
  }

  // Potvrdi sve akorde iz teksta (dijelovi van teksta se ne ocjenjuju); vraća koliko ih je.
  function confirmAll(ch) {
    let n = 0;
    for (const c of ch) if (c.c !== "X") { c.confirmed = true; n++; }
    return n;
  }

  // Povlačenje ivice akorda i: „start“ je granica s prethodnim, „end“ sa sljedećim.
  // Bez push susjed se samo skraćuje (stane prije njega); s push ga gura (kao kucanje).
  function resizeEdge(ch, i, edge, t, push) {
    const b = edge === "start" ? i : i + 1;
    return push ? pushBoundary(ch, b, t) : setBoundary(ch, b, t);
  }

  // Koji akord potvrđuje „Potvrdi akord“: dok pjesma svira onaj koji se čuje, u pauzi izabrani.
  // Dio van teksta (X) se ne potvrđuje; -1 = nema šta.
  function confirmTarget(ch, playing, now, sel) {
    const i = playing ? ch.findIndex(c => now >= c.s && now < c.e) : sel;
    return i >= 0 && i < ch.length && ch[i].c !== "X" ? i : -1;
  }

  // Briše akord i: njegovo vrijeme dobija prethodni (prvi: sljedeći). Ako se tako sretnu dva ista akorda
  // iz istog dijela, spoje se. Vraća indeks akorda koji je preuzeo vrijeme, ili -1.
  function deleteChord(ch, i) {
    if (ch.length < 2 || i < 0 || i >= ch.length) return -1;
    const k = i > 0 ? i - 1 : 0;
    if (i > 0) ch[i - 1].e = ch[i].e; else ch[1].s = ch[0].s;
    ch.splice(i, 1);
    const a = ch[k], b = ch[k + 1];
    if (b && a.c === b.c && a.sec === b.sec) {
      a.e = b.e; a.confirmed = !!(a.confirmed && b.confirmed); a.flag = !!(a.flag || b.flag);
      ch.splice(k + 1, 1);
    }
    return k;
  }

  // Broj s imenicom: 1 akord, 2–4 akorda, 5 akorada (11–14 kao 5).
  function plural(n, one, few, many) {
    const d = n % 10, h = n % 100;
    if (d === 1 && h !== 11) return `${n} ${one}`;
    return `${n} ${d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many}`;
  }

  // Poruka provjere editora (odgovor /api/chart/check) dok se kuca.
  function checkMessage(res) {
    if (res.error) return {kind: "err", text: res.error, line: res.line};
    const empty = res.empty || [];
    const slots = empty.length
      ? ` · nepopunjeno ${plural(empty.length, "mjesto", "mjesta", "mjesta")} za stih (${empty.length === 1 ? "red" : "redovi"} ${
          empty.slice(0, 8).join(", ")}${empty.length > 8 ? ", …" : ""})`
      : "";
    const ch = res.changes || [];
    if (!ch.length) return {kind: "ok", text: `Akordi isti kao na traci ✓${slots}`};
    const one = x => x.op === "promijenjen" ? `red ${x.line}: ${x.old} → ${x.c}`
      : x.op === "dodan" ? `red ${x.line}: dodan ${x.c}` : `red ${x.line}: izbrisan ${x.old}`;
    const shown = ch.slice(0, 6).map(one).join(" · ");
    const more = ch.length > 6 ? ` … i još ${ch.length - 6}` : "";
    return {kind: "warn", text: `Na traci bi se promijenilo ${plural(ch.length, "akord", "akorda", "akorada")}: ${shown}${more}${slots}`};
  }

  // Oblik po broju: 1 (i 21…), 2–4 (bez 12–14), ostalo.
  function form(n, one, few, many) {
    const d = n % 10, h = n % 100;
    return d === 1 && h !== 11 ? one : d >= 2 && d <= 4 && (h < 12 || h > 14) ? few : many;
  }

  // Poruka nakon rasporeda zalijepljenog teksta (odgovor /api/chart/fill).
  function fillMessage(r) {
    const empty = r.prazno ? `prazno ostalo ${plural(r.prazno, "mjesto", "mjesta", "mjesta")}` : "";
    if (!r.popunjeno) return `Nijedan novi stih nije upisan${empty ? ", " + empty : ""}.`;
    const parts = [];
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

  // Granica dijela: akord iz teksta (bez X) čiji je početak najbliži vremenu t; vraća njegov redni broj.
  function boundaryIndex(ch, t) {
    let best = -1, bestD = Infinity, k = -1;
    for (const c of ch) {
      if (c.c === "X") continue;
      k++;
      const d = Math.abs(c.s - t);
      if (d < bestD) { bestD = d; best = k; }
    }
    return best;
  }

  // Isto pravilo kao engine/chart.py is_instrumental: dio bez pjevanja po nazivu.
  const INSTRUMENTAL = /^\s*(intro|uvod|instrumental|solo|outro|interlude|me(đ|dj)uigra|za(vr|vrš)etak)/i;
  function isInstrumental(name) { return !!name && INSTRUMENTAL.test(name); }

  // Poruka uz prijedlog iz trake (solo ili pomjerena granica dijela).
  function sectionMessage(r) {
    let text = `Prijedlog: „${r.naziv}“, stihovi su pomjereni`;
    if (r.prazno) text += `, prazno ostalo ${plural(r.prazno, "mjesto", "mjesta", "mjesta")}`;
    text += ".";
    const left = (r.visak || []).length;
    if (left) text += ` Bez mjesta ${form(left, "je ostao", "su ostala", "je ostalo")} ${plural(left, "stih", "stiha", "stihova")} (vidi ispod).`;
    return text + " Pregledaj pa Primijeni.";
  }

  // Transpozicija oznake kao engine/align.py transpose_label (povisilice, H = B).
  const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
  const FLAT = {Db: "C#", Eb: "D#", Gb: "F#", Ab: "G#", Bb: "A#", Cb: "B", Fb: "E", "E#": "F", "B#": "C"};
  const pc = (l, acc) => { const n = (l === "H" ? "B" : l) + acc; return NAMES.indexOf(FLAT[n] || n); };
  const up = (i, semis) => NAMES[((i + semis) % 12 + 12) % 12];
  function transposeLabel(label, semis) {
    if (label === "N" || label === "X") return label;
    const m = /^([A-H])([#b]?)(.*?)(?:\/([A-H])([#b]?))?$/.exec(label);
    if (!m) return label;
    return up(pc(m[1], m[2]), semis) + m[3] + (m[4] ? "/" + up(pc(m[4], m[5]), semis) : "");
  }

  // Pomak teksta prema snimku u tonovima: +2 polutona = „+1 ton“, +1 = „+½ tona“.
  function toneShiftLabel(semis) {
    if (!semis) return "original";
    const n = Math.abs(semis), whole = Math.floor(n / 2), half = n % 2 ? "½" : "";
    const num = (whole || !half ? String(whole) : "") + half;
    const word = n === 2 || n === 3 ? "ton" : "tona";
    return (semis > 0 ? "+" : "−") + num + " " + word;
  }

  // `transpose` u podacima: koliko polutona dodati akordu iz teksta da se dobije snimak. Tekst je obrnuto.
  const SHIFTS = [-5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 6];
  function textShift(transpose) { return ((-(transpose || 0) + 5) % 12 + 12) % 12 - 5; }
  function shiftOptions(chords) {  // primjer: zadnji akord pjesme (najčešće tonika)
    const ref = [...chords].reverse().find(c => c.c !== "X" && c.c !== "N")?.c;
    return SHIFTS.map(v => ({value: v, text: !ref ? toneShiftLabel(v)
      : v ? `${toneShiftLabel(v)} (${ref} → ${transposeLabel(ref, v)})` : `original (${ref})`}));
  }

  return {setBoundary, pushBoundary, setTextStart, setTextEnd, tapStartIndex, confirmAll, resizeEdge, confirmTarget,
          deleteChord, checkMessage, fillMessage, boundaryIndex, isInstrumental, sectionMessage,
          transposeLabel, toneShiftLabel, textShift, shiftOptions};
})();

if (typeof module !== "undefined") module.exports = GL;
