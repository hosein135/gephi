"""Local page over the ISCAS'85 netlist database. Gephi opens the same GEXF files."""

from __future__ import annotations

import json
import os
import re
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import iscas

ROOT = Path(os.environ.get("GEPHI_IC_ROOT", Path(__file__).resolve().parents[1]))
FRONTEND = ROOT / "frontend"
HOST = os.environ.get("GEPHI_IC_HOST", "127.0.0.1")
PORT = int(os.environ.get("GEPHI_IC_PORT", "3020"))


def gephi_available() -> str | None:
    for directory in os.environ.get("PATH", "").split(os.pathsep):
        candidate = Path(directory) / "gephi"
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return None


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
        if parsed.path == "/api/gephi":
            name = parse_qs(parsed.query).get("name", ["c17"])[0]
            if not re.fullmatch(r"c[0-9]+|iscas85-catalog", name):
                self.send_json(404, {"error": f"Unknown circuit {name}"})
                return
            gexf_path = iscas.GEXF_DIR / f"{name}.gexf"
            if not gexf_path.is_file():
                iscas.build()
            if not gexf_path.is_file():
                self.send_json(404, {"error": f"No GEXF for {name}"})
                return
            binary = gephi_available()
            gexf = str(gexf_path)
            display = os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
            if not binary:
                self.send_json(200, {"ok": False, "gexf": gexf, "error": "pkgs.gephi is not on PATH."})
                return
            if not display:
                self.send_json(
                    200,
                    {
                        "ok": False,
                        "gexf": gexf,
                        "error": "No graphical session. From a desktop, run: gephi " + gexf,
                    },
                )
                return
            subprocess.Popen(  # noqa: S603
                [binary, gexf],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            self.send_json(200, {"ok": True, "gexf": gexf})
            return

        relative = "index.html" if parsed.path in {"", "/"} else parsed.path.lstrip("/")
        if relative.startswith("api/") or ".." in relative.split("/"):
            self.send_error(404)
            return
        file_path = (FRONTEND / relative).resolve()
        if not str(file_path).startswith(str(FRONTEND.resolve())) or not file_path.is_file():
            self.send_error(404)
            return
        kind = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "text/javascript; charset=utf-8",
        }.get(file_path.suffix, "application/octet-stream")
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def main() -> None:
    iscas.build()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"ISCAS'85 explorer at http://{HOST}:{PORT}/")
    server.serve_forever()


if __name__ == "__main__":
    main()
