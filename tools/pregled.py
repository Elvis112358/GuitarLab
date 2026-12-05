"""Stranica za pregled provjerenih akorada.

  python -m tools.pregled "<pjesma>" [--training training] [--work work] [--gt ground_truth] [--config cfg.json]

Pokrene lokalni server (127.0.0.1), napravi prijedlog vremena iz akordi.txt i otvori stranicu u pregledniku.
"""
import argparse
import json
import re
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from engine.config import AnalysisConfig, load_config
from tools.lyricfill import fill_lyrics
from tools.groundtruth import (MAX_CHART_TEXT, Paths, apply_chart_text, boundary_proposal, build_candidate, change_chord,
                               check_chart_text, editor_text, load_draft, reload_chart, save_ground_truth,
                               solo_proposal, song_paths, transpose_chart, vocal_suggestions)

PAGE = Path(__file__).with_name("pregled.html")
LOGIC = Path(__file__).with_name("pregled.js")
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")
_TYPES = {".mp3": "audio/mpeg", ".wav": "audio/wav"}


MAX_BODY = 8_000_000  # bajtova; podaci pjesme + tekst su daleko manji


def make_server(song: str, p: Paths, cfg: AnalysisConfig, port: int = 0) -> ThreadingHTTPServer:
    state: dict = {"data": None}

    def current() -> dict:
        if state["data"] is None:
            state["data"] = load_draft(song, p) or build_candidate(song, p, cfg)
        return state["data"]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # tiho; greške idu kao JSON na stranicu
            pass

        def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: int, obj):
            self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _audio(self):
            audio, _, _ = song_paths(song, p)
            size = audio.stat().st_size
            ctype = _TYPES.get(audio.suffix.lower(), "application/octet-stream")
            m = _RANGE.fullmatch(self.headers.get("Range", "").strip())
            with open(audio, "rb") as f:
                if not m or (not m.group(1) and not m.group(2)):
                    return self._send(200, f.read(), ctype, {"Accept-Ranges": "bytes"})
                if m.group(1):
                    start = int(m.group(1))
                    end = min(int(m.group(2)) if m.group(2) else size - 1, size - 1)
                else:  # bytes=-N: zadnjih N bajta
                    start, end = max(size - int(m.group(2)), 0), size - 1
                if start > end or start >= size:
                    return self._send(416, b"", ctype, {"Content-Range": f"bytes */{size}"})
                f.seek(start)
                body = f.read(end - start + 1)
            self._send(206, body, ctype, {"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{size}"})

        def _foreign(self) -> bool:
            """Samo stranica s ovog servera: Host i Origin moraju biti 127.0.0.1/localhost na našem portu."""
            port = self.server.server_address[1]
            ours = {f"127.0.0.1:{port}", f"localhost:{port}"}
            origin = self.headers.get("Origin")
            if self.headers.get("Host") not in ours or (origin is not None and origin.removeprefix("http://") not in ours):
                self._json(403, {"error": "Zahtjev nije s ove stranice"})
                return True
            return False

        def do_GET(self):
            if self._foreign():
                return
            try:
                if self.path in ("/", "/index.html"):
                    return self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
                if self.path == "/pregled.js":
                    return self._send(200, LOGIC.read_bytes(), "text/javascript; charset=utf-8")
                if self.path == "/audio":
                    return self._audio()
                if self.path == "/api/song":
                    return self._json(200, current())
                self._json(404, {"error": "Nema te stranice"})
            except (ValueError, FileNotFoundError) as e:
                self._json(400, {"error": str(e)})

        def do_POST(self):
            if self._foreign():
                return
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
                return self._json(415, {"error": "Očekujem application/json"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                if length > MAX_BODY:
                    return self._json(413, {"error": "Zahtjev je prevelik"})
                body = json.loads(self.rfile.read(length) or b"{}")
                if isinstance(body.get("data"), dict):
                    body["data"]["song"] = song  # naziv određuje server, nikad stranica
                if self.path == "/api/realign":
                    state["data"], summary = reload_chart(body.get("data") or state["data"], song, p, cfg)
                    return self._json(200, {**state["data"], "summary": summary})
                if self.path == "/api/chart/text":
                    return self._json(200, {"text": editor_text(body.get("data") or state["data"], song, p)})
                if self.path == "/api/sections/solo":  # prijedlog za editor; ništa se ne upisuje
                    text, report = solo_proposal(body["data"], song, p, body["sec"], body["solo"])
                    return self._json(200, {"text": text, "report": report})
                if self.path == "/api/sections/boundary":
                    text, report = boundary_proposal(body["data"], song, p, body["sec"], body["k"])
                    return self._json(200, {"text": text, "report": report})
                if self.path == "/api/sections/vocal":
                    return self._json(200, {"suggest": vocal_suggestions(body.get("data") or state["data"], song, p, cfg)})
                if self.path == "/api/chord":  # dupli klik na akord: nova oznaka, upisuje se u akordi.txt
                    state["data"], summary = change_chord(body["data"], song, p, cfg, body["k"], body["label"])
                    return self._json(200, {**state["data"], "summary": summary})
                if self.path == "/api/chart/transpose":  # samo tekst (pjesmarica, izvoz); traka ostaje
                    state["data"] = transpose_chart(body["data"], song, p, body["shift"])
                    return self._json(200, state["data"])
                if self.path in ("/api/chart", "/api/chart/check", "/api/chart/fill"):
                    text = body["text"]
                    if not isinstance(text, str):
                        raise TypeError("tekst mora biti string")
                    if len(text) > MAX_CHART_TEXT:
                        return self._json(413, {"error": "Tekst je prevelik"})
                if self.path == "/api/chart/fill":  # samo raspored u editoru; ništa se ne upisuje
                    lyrics = body["lyrics"]
                    if not isinstance(lyrics, str):
                        raise TypeError("tekst pjesme mora biti string")
                    if len(lyrics) > MAX_CHART_TEXT:
                        return self._json(413, {"error": "Tekst pjesme je prevelik"})
                    filled, report = fill_lyrics(text, lyrics)
                    return self._json(200, {"text": filled, "report": report})
                if self.path == "/api/chart/check":
                    return self._json(200, check_chart_text(text, body.get("data") or state["data"]))
                if self.path == "/api/chart":
                    state["data"], summary = apply_chart_text(text, body["data"], song, p, cfg)
                    return self._json(200, {**state["data"], "summary": summary})
                if self.path == "/api/save":
                    data = body["data"]
                    data["song"] = song  # naziv fajla određuje server, nikad stranica
                    path = save_ground_truth(data, p, confirm=bool(body.get("confirm")))
                    data["reviewed"] = bool(body.get("confirm"))
                    state["data"] = data
                    return self._json(200, {"path": str(path), "reviewed": data["reviewed"]})
                self._json(404, {"error": "Nema te adrese"})
            except (ValueError, FileNotFoundError, KeyError, TypeError) as e:
                self._json(400, {"error": str(e)})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv=None) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="python -m tools.pregled", description="Pregled provjerenih akorada")
    ap.add_argument("song")
    ap.add_argument("--training", type=Path, default=Path("training"))
    ap.add_argument("--work", type=Path, default=Path("work"))
    ap.add_argument("--gt", type=Path, default=Path("ground_truth"))
    ap.add_argument("--config", type=Path)
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args(argv)
    try:
        cfg = load_config(a.config)
        p = Paths(a.training, a.work, a.gt)
        song_paths(a.song, p)
    except (ValueError, FileNotFoundError) as e:
        print(f"Greška: {e}", file=sys.stderr)
        return 1
    srv = make_server(a.song, p, cfg, a.port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"Pregled: {url}  (Ctrl+C za kraj)", flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
