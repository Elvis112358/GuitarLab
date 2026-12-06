YT = "https://youtu.be/dQw4w9WgXcQ"


def doc(akord="Am", tekst="Godine prolaze"):
    return {"format": 1, "tonalitet": "Am", "dijelovi": [
        {"naziv": "Uvod", "instrumental": True, "taktovi": [{"akordi": [akord]}, {"akordi": ["C", "G"]}]},
        {"naziv": "Strofa 1", "instrumental": False, "taktovi": [{"akordi": ["Am"], "tekst": tekst}]},
    ]}


def new_version(c, h, naziv="Godine prolaze", izvodjac="Bajaga i Instruktori", **kw):
    body = {"naziv": naziv, "izvodjac": izvodjac, "doc": doc(), "javno": True, "youtube": YT, **kw}
    r = c.post("/api/versions", json=body, headers=h)
    assert r.status_code == 201, r.text
    return r.json()["id"]
