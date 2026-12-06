"""Prijedlozi iz zajednice (samo admin): razlike serverske verzije i lokalne pjesme po taktu.

Takt se poredi isto kako ga objava dijeli (desktop/objava.py). Automatska izmjena ({k, label} za postojeću rutu
review/chord) samo kad pjesma ima nacrt, broj akorada u taktu je isti, svaki promijenjeni akord u tom taktu počinje
i server ga je promijenio u svakom taktu u kom taj akord zvuči (inače bi Usvoji promijenio i taktove koje server nije
dirao); takvi kasniji taktovi su dio istog prijedloga („taktova“). Izmjene idu od zadnjeg akorda prema prvom, jer
spajanje istih susjeda na traci pomjeri samo indekse iza promijenjenog. Inače je prijedlog ručni. Kad se broj dijelova
ili taktova razlikuje, prijedloga nema: vraća se tekst servera za ručno poređenje u editoru.
"""
import json

from desktop.izvor import read_izvor, write_izvor
from desktop.library import SongRef
from desktop.objava import STATE, bar_chord_slots, bar_starts, build_doc, song_source
from tools.docchart import DocChartError, doc_to_chart

NO_CHORD = ("N", "X")  # review/chord ih ne prima


def _shape(doc: dict) -> list[int]:
    return [len(p.get("taktovi") or []) for p in doc.get("dijelovi") or []]


def _bars(doc: dict) -> list[tuple[int, int, str, list[str]]]:
    return [(d, t, p["naziv"], [str(a) for a in b.get("akordi") or []])
            for d, p in enumerate(doc["dijelovi"]) for t, b in enumerate(p["taktovi"])]


def proposals(ref: SongRef, server_version: dict) -> dict:
    src = song_source(ref)
    local_doc, _, _ = build_doc(src["chords"], src["beats"], src["key"], src["sections"], src["lines"])
    remote_doc = server_version["doc"]
    if _shape(local_doc) != _shape(remote_doc):
        try:
            text = doc_to_chart(remote_doc)
        except DocChartError as e:
            text = f"# Tekst servera se ne može prikazati kao akordi.txt: {e}\n"
        return {"struktura_ista": False, "prijedlozi": [], "tekst_servera": text}
    starts = bar_starts(src["beats"])
    local, remote = _bars(local_doc), [b[3] for b in _bars(remote_doc)]
    slots = bar_chord_slots(src["chords"], starts) if src["draft"] else None
    if slots is not None and [len(s) for s in slots] != [len(b[3]) for b in local]:
        slots = None
    where: dict[int, list[tuple[int, int]]] = {}  # akord trake -> (takt, mjesto) gdje zvuči
    for i, bar in enumerate(slots or []):
        for j, (ks, _) in enumerate(bar):
            for k in ks:
                where.setdefault(k, []).append((i, j))
    covered: set[tuple[int, int]] = set()
    out = []
    for i, (d, t, name, old) in enumerate(local):
        new = remote[i]
        if old == new:
            continue
        same_len = len(old) == len(new)
        diffs = [j for j in range(len(old)) if old[j] != new[j] and (i, j) not in covered] if same_len else None
        if diffs == []:
            continue  # već u prijedlogu takta u kom akord počinje
        changes, span = None, 1
        if slots is not None and same_len:
            pairs, cov = [], set()
            for j in diffs:
                ks, here = slots[i][j]
                if not here or len(ks) != 1 or new[j] in NO_CHORD:
                    break
                spots = where[ks[0]]
                if any(len(remote[i2]) != len(local[i2][3]) or remote[i2][j2] != new[j] for i2, j2 in spots):
                    break
                pairs.append((ks[0], new[j]))
                cov.update(spots)
            else:
                changes = [{"k": k, "label": label} for k, label in sorted(pairs, reverse=True)]
                covered |= cov
                span = max(i2 for i2, _ in cov) - i + 1
        out.append({"dio": d, "takt": t, "naziv_dijela": name, "od_s": round(starts[i], 3), "stari": old,
                    "novi": new, "izmjene": changes, "rucno": changes is None, "taktova": span})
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
