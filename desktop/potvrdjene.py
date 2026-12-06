"""„Objavi potvrđene“ (samo admin): pjesme s pregledanim ground truth idu na server preko Elvisovog naloga, javno i s
tekstom. Mjerna pjesma (Sinan) se nikad ne objavljuje kao potvrđena. Nepromijenjen dokument ne pravi novu reviziju."""
import hashlib
import json
import re
import unicodedata

from desktop.izvor import read_izvor
from desktop.library import SongRef, _read, list_songs, split_title
from desktop.objava import ObjavaError, publish, published, song_payload, update_settings, version_meta
from desktop.settings import Settings

MJERNE = frozenset({"jos uvek seca me sve na tebe"})  # normalizovani nazivi pjesama samo za mjerenje (CLAUDE.md)


def normalize_title(s: str) -> str:
    s = s.casefold().replace("đ", "dj")
    s = "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^\w\s]", " ", s).split())


def doc_hash(doc: dict) -> str:
    return hashlib.sha256(json.dumps(doc, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def confirmed_songs(settings: Settings) -> list[SongRef]:
    out = []
    for ref in list_songs(settings):
        if normalize_title(split_title(ref.folder)[1]) in MJERNE:
            continue
        gt = _read(ref.source.gt / f"{ref.folder}.json")
        if gt and gt.get("reviewed") is True:
            out.append(ref)
    return out


def _state(ref: SongRef, oblak) -> tuple[str, dict | None]:
    """nova | za_azuriranje (doc) | postavke (doc isti, a vidljivost, link ili taktovi ne) | bez_izmjena | bez_linka;
    ObjavaError ako pjesma nema analize."""
    if not read_izvor(ref).get("youtube"):
        return "bez_linka", None
    st = published(ref, oblak)
    if st is None:
        return "nova", None
    p = song_payload(ref)
    if st.get("doc_hash") != doc_hash(p["doc"]):
        return "za_azuriranje", st
    return ("bez_izmjena" if st.get("meta_hash") == doc_hash(version_meta(p, True, True)) else "postavke"), st


def pending(settings: Settings, oblak) -> dict:
    out = {"nove": 0, "za_azuriranje": 0, "bez_linka": 0}
    key = {"nova": "nove", "za_azuriranje": "za_azuriranje", "postavke": "za_azuriranje", "bez_linka": "bez_linka"}
    for ref in confirmed_songs(settings):
        try:
            s, _ = _state(ref, oblak)
        except ObjavaError:
            continue  # bez analize: vidi se tek u izvještaju objave
        if s in key:
            out[key[s]] += 1
    return out


def publish_confirmed(settings: Settings, oblak, web_url: str | None) -> dict:
    from desktop.oblak import OblakError

    out = {"objavljeno": [], "azurirano": [], "bez_izmjena": [], "bez_linka": [], "novija_na_serveru": [],
           "greske": []}
    for ref in confirmed_songs(settings):
        try:
            s, _ = _state(ref, oblak)
            if s in ("bez_linka", "bez_izmjena"):
                out[s].append(ref.folder)
                continue
            if s == "postavke":
                update_settings(oblak, ref, True, True)
            else:
                publish(oblak, ref, True, True, web_url)
            out["objavljeno" if s == "nova" else "azurirano"].append(ref.folder)
        except OblakError as e:
            if e.status == 409:
                out["novija_na_serveru"].append(ref.folder)
            elif e.status == 401:
                raise
            else:
                out["greske"].append({"pjesma": ref.folder, "poruka": str(e)})
        except ObjavaError as e:
            out["greske"].append({"pjesma": ref.folder, "poruka": str(e)})
    return out
