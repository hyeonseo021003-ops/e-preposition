"""
Serve the browser sim and JSON scenarios (stdlib only).

From repo root (so `e_preposition` is importable):
  PYTHONPATH=. python -m e_preposition.web

Then open http://127.0.0.1:8765/
"""

from __future__ import annotations

import argparse
import json
import urllib.parse
import webbrowser
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

from e_preposition.sim.scenario import build_scenario_dict


STATIC = Path(__file__).resolve().parent / "static"
DEFAULT_DATA = Path(__file__).resolve().parent.parent / "data"


class SimHandler(SimpleHTTPRequestHandler):
    data_dir = DEFAULT_DATA

    def log_message(self, format: str, *args) -> None:
        print("[%s] %s" % (self.log_date_time_string(), format % args))

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/scenario":
            qs = urllib.parse.parse_qs(parsed.query or "")
            try:
                idx = int(qs.get("event", ["0"])[0])
            except ValueError:
                idx = 0
            try:
                body = json.dumps(build_scenario_dict(idx, self.data_dir)).encode("utf-8")
            except FileNotFoundError:
                self.send_error(
                    503,
                    "Missing data files. Run: PYTHONPATH=. python -m e_preposition.scripts.generate_dataset",
                )
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return

        if path == "/" or path == "/index.html":
            index = STATIC / "index.html"
            data = index.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        if path.startswith("/static/"):
            rel = path[len("/static/") :].lstrip("/")
            if ".." in rel or rel.startswith("/"):
                self.send_error(400)
                return
            target = (STATIC / rel).resolve()
            if not str(target).startswith(str(STATIC.resolve())) or not target.is_file():
                self.send_error(404)
                return
            data = target.read_bytes()
            ctype = "application/javascript" if rel.endswith(".js") else "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
            return

        self.send_error(404)

    def translate_path(self, path: str) -> str:
        return str(STATIC / "index.html")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Override path to data/ (default: e_preposition/data)",
    )
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if args.data_dir is not None:
        SimHandler.data_dir = args.data_dir.resolve()

    httpd = ThreadingHTTPServer((args.host, args.port), SimHandler)
    url = f"http://{args.host}:{args.port}/"
    print("E-Pre-Positioning web sim")
    print(f"  Open: {url}")
    print("  Stop: Ctrl+C")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        httpd.server_close()


if __name__ == "__main__":
    main()
