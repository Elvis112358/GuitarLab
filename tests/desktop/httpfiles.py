"""Lokalni HTTP server za testove preuzimanja: služi folder, po želji s Range (206) ili bez njega (uvijek 200)."""
import http.server
import threading
from contextlib import contextmanager
from pathlib import Path


def _handler(root: Path, ranges: bool, log: list):
    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            log.append((self.path, self.headers.get("Range")))
            p = root / self.path.lstrip("/").split("?")[0]
            if not p.is_file():
                self.send_response(404)
                self.end_headers()
                return
            data = p.read_bytes()
            rng = self.headers.get("Range")
            if ranges and rng and rng.startswith("bytes="):
                start = int(rng[6:].split("-")[0])
                if start >= len(data):
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{len(data)}")
                    self.end_headers()
                    return
                body = data[start:]
                self.send_response(206)
                self.send_header("Content-Range", f"bytes {start}-{len(data) - 1}/{len(data)}")
            else:
                body = data
                self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    return H


@contextmanager
def serve(root: Path, ranges: bool = True):
    """Daje (osnovni URL, log zahtjeva)."""
    log: list = []
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _handler(Path(root), ranges, log))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}", log
    finally:
        srv.shutdown()
        srv.server_close()


@contextmanager
def serve_cut(root: Path, cut: int):
    """Server koji najavi cijeli fajl (Content-Length), pošalje prvih `cut` bajtova i zatvori vezu."""
    log: list = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            log.append((self.path, self.headers.get("Range")))
            data = (Path(root) / self.path.lstrip("/")).read_bytes()
            self.send_response(200)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data[:cut])
            self.wfile.flush()
            self.close_connection = True

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        yield f"http://127.0.0.1:{srv.server_address[1]}", log
    finally:
        srv.shutdown()
        srv.server_close()
