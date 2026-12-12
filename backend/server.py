"""Local page over the ISCAS'85 netlist database, drawn in Gephi Lite."""

from __future__ import annotations

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import iscas

ROOT = Path(os.environ.get("GEPHI_IC_ROOT", Path(__file__).resolve().parents[1]))
FRONTEND = ROOT / "frontend"
LITE_BUILD = ROOT / "vendor" / "gephi-lite" / "packages" / "gephi-lite" / "build"
HOST = os.environ.get("GEPHI_IC_HOST", "127.0.0.1")
PORT = int(os.environ.get("GEPHI_IC_PORT", "3020"))
GEXF_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.gexf$")
MIME = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".map": "application/json; charset=utf-8",
    ".wasm": "application/wasm",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".gexf": "application/xml; charset=utf-8",
}


def inside(root: Path, path: Path) -> bool:
    root_s = os.path.normcase(str(root.resolve()))
    path_s = os.path.normcase(str(path))
    return path_s == root_s or path_s.startswith(root_s + os.sep)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        print(f"[gephi-ic] {self.address_string()} {fmt % args}")

    def send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_bytes(self, status: int, body: bytes, content_type: str, cors: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if cors:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_path(self, path: Path, cors: bool = False) -> None:
        self.send_bytes(200, path.read_bytes(), MIME.get(path.suffix.lower(), "application/octet-stream"), cors)

    def serve_gexf(self, raw_name: str) -> None:
        name = unquote(raw_name)
        if not GEXF_NAME.fullmatch(name):
            self.send_error(404)
            return
        path = (iscas.GEXF_DIR / name).resolve()
        if not inside(iscas.GEXF_DIR, path) or not path.is_file():
            self.send_error(404)
            return
        self.send_path(path, cors=True)

    def serve_lite(self, path: str, query: str) -> None:
        index = LITE_BUILD / "index.html"
        if path == "/gephi-lite":
            location = "/gephi-lite/" + (f"?{query}" if query else "")
            self.send_response(302)
            self.send_header("Location", location)
            self.end_headers()
            return
        if not index.is_file():
            message = (
                "<!DOCTYPE html><html><body><p>Gephi Lite is not built yet. "
                "From the project directory, run <code>bash run.sh</code>. "
                "That clones https://github.com/gephi/gephi-lite and builds it.</p></body></html>"
            )
            self.send_bytes(503, message.encode("utf-8"), "text/html; charset=utf-8")
            return
        relative = unquote(path[len("/gephi-lite/") :]).lstrip("/")
        if relative in {"", "index.html"}:
            self.send_path(index)
            return
        if ".." in relative.split("/"):
            self.send_error(404)
            return
        target = (LITE_BUILD / relative).resolve()
        if inside(LITE_BUILD, target) and target.is_file():
            self.send_path(target)
            return
        if Path(relative).suffix:
            self.send_error(404)
            return
        self.send_path(index)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/api/circuits":
            self.send_json(200, {"circuits": iscas.list_circuits()})
            return
        if parsed.path == "/api/graph":
            name = parse_qs(parsed.query).get("name", ["c17"])[0]
            graph = iscas.graph(name)
            if graph is None:
                self.send_json(404, {"error": f"Unknown circuit {name}"})
                return
            self.send_json(200, graph)
            return
        if parsed.path.startswith("/gexf/"):
            self.serve_gexf(parsed.path[len("/gexf/") :])
            return
        if parsed.path == "/gephi-lite" or parsed.path.startswith("/gephi-lite/"):
            self.serve_lite(parsed.path, parsed.query)
            return

        relative = "index.html" if parsed.path in {"", "/"} else unquote(parsed.path.lstrip("/"))
        if relative.startswith("api/") or ".." in relative.split("/"):
            self.send_error(404)
            return
        file_path = (FRONTEND / relative).resolve()
        if not inside(FRONTEND, file_path) or not file_path.is_file():
            self.send_error(404)
            return
        self.send_path(file_path)


def main() -> None:
    iscas.build()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"ISCAS'85 explorer at http://{HOST}:{PORT}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
