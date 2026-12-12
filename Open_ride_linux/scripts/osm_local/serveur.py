"""Petit serveur HTTP qui répond comme /api/interpreter d'Overpass, à partir d'une base locale (lot MR18).

POST ou GET `data=<requête Overpass QL>` : la requête est passée à `osm3s_query --db-dir=<base>` et sa réponse rendue
telle quelle. Un seul client à la fois (le compilateur), sur 127.0.0.1 seulement (port publié par Docker).
"""
import subprocess
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, HTTPServer

DB, PORT = sys.argv[1], int(sys.argv[2])


class Handler(BaseHTTPRequestHandler):
    def _answer(self, query: str) -> None:
        run = subprocess.run(["osm3s_query", f"--db-dir={DB}"], input=query.encode("utf-8"),
                             capture_output=True, timeout=600)
        body = run.stdout
        ok = run.returncode == 0 and body.strip()
        self.send_response(200 if ok else 500)
        self.send_header("Content-Type", "application/json" if body[:1] == b"{" else "text/plain")
        self.send_header("Content-Length", str(len(body if ok else run.stderr)))
        self.end_headers()
        self.wfile.write(body if ok else run.stderr)

    def do_POST(self) -> None:  # noqa: N802
        raw = self.rfile.read(int(self.headers.get("Content-Length", "0"))).decode("utf-8")
        form = urllib.parse.parse_qs(raw)
        self._answer(form["data"][0] if "data" in form else raw)

    def do_GET(self) -> None:  # noqa: N802
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if "data" not in q:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"overpass local OpenRide\n")
            return
        self._answer(q["data"][0])

    def log_message(self, *args) -> None:
        pass


HTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
