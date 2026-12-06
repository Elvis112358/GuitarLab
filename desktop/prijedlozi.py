"""Prijedlozi iz zajednice (samo admin): razlike serverske verzije i lokalne pjesme po taktu.

Takt se poredi isto kako ga objava dijeli (desktop/objava.py). Automatska izmjena ({k, label} za postojeću rutu
review/chord) samo kad pjesma ima nacrt, broj akorada u taktu je isti i svaki promijenjeni akord u tom taktu počinje;
inače je prijedlog ručni. Kad se broj dijelova ili taktova razlikuje, prijedloga nema: vraća se tekst servera za
ručno poređenje u editoru.
"""
import json

from desktop.izvor import read_izvor, write_izvor
from desktop.library import SongRef
from desktop.objava import STATE, bar_chord_refs, bar_starts, build_doc, song_source
from tools.docchart import DocChartError, doc_to_chart


def _shape(doc: dict) -> list[int]:
    return [len(p.get("taktovi") or []) for p in doc.get("dijelovi") or []]


def proposals(ref: SongRef, server_version: dict) -> dict:
    src = song_source(ref)
    local, _, _ = build_doc(src["chords"], src["beats"], src["key"], src["sections"], src["lines"])
    remote = server_version["doc"]
    if _shape(local) != _shape(remote):
        try:
            text = doc_to_chart(remote)
        except DocChartError as e:
            text = f"# Tekst servera se ne može prikazati kao akordi.txt: {e}\n"
        return {"struktura_ista": False, "prijedlozi": [], "tekst_servera": text}
    starts = bar_starts(src["beats"])
    refs = bar_chord_refs(src["chords"], starts) if src["draft"] else None
    out, i = [], 0
    for d, (lp, rp) in enumerate(zip(local["dijelovi"], remote["dijelovi"])):
        for t, (lb, rb) in enumerate(zip(lp["taktovi"], rp["taktovi"])):
            old, new = list(lb["akordi"]), [str(a) for a in rb.get("akordi") or []]
            if old != new:
                changes = None
                if refs is not None and len(old) == len(new):
                    pairs = [(refs[i][j], new[j]) for j in range(len(old)) if old[j] != new[j]]
                    if all(k is not None for k, _ in pairs):
                        changes = [{"k": k, "label": label} for k, label in pairs]
                out.append({"dio": d, "takt": t, "naziv_dijela": lp["naziv"], "od_s": round(starts[i], 3),
                            "stari": old, "novi": new, "izmjene": changes, "rucno": changes is None})
            i += 1
    return {"struktura_ista": True, "prijedlozi": out, "tekst_servera": None}


def set_base(ref: SongRef, server_version: dict) -> None:
    """Serverska revizija postaje osnova (izvor.json za uvezene, objava.json za svoje), da objava ne dobije 409."""
    vid, rev = server_version["id"], int(server_version["revizija"])
    iz = read_izvor(ref)
    if iz.get("version_id") == vid:
        write_izvor(ref, revizija=rev)
        return
    path = ref.work_dir / STATE
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        st = None
    if not isinstance(st, dict) or st.get("version_id") != vid:
        raise ValueError("Ova pjesma nije vezana za tu verziju na serveru")
    from desktop.preuzimanje import replace_file

    st["revizija"] = rev
    tmp = path.with_name(STATE + ".tmp")
    tmp.write_text(json.dumps(st), encoding="utf-8")
    replace_file(tmp, path)
