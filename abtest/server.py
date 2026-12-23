"""Local web server for the demo. Standard library only.

  python -m abtest.server
"""
from __future__ import annotations

import argparse
import json
import webbrowser
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .evidence import calibration, repeated
from .experiment import DAYS, SCENARIOS, plain, run_scenario

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
MAX_SEED = 9999
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}


class BadRequest(ValueError):
    pass


def options() -> dict:
    return {"days": DAYS, "max_seed": MAX_SEED,
            "scenarios": [{"id": key, "title": s.title, "seed": s.seed} for key, s in SCENARIOS.items()]}


@lru_cache(maxsize=64)
def run(scenario: str, seed: int) -> dict:
    return plain(run_scenario(scenario, seed))


def run_from_query(query: dict) -> dict:
    scenario = query.get("scenario", [""])[0]
    if scenario not in SCENARIOS:
        raise BadRequest("Unknown scenario.")
    try:
        seed = int(query["seed"][0])
    except (KeyError, ValueError):
        raise BadRequest("seed must be a whole number.") from None
    if not 0 <= seed <= MAX_SEED:
        raise BadRequest(f"seed must be between 0 and {MAX_SEED}.")
    return run(scenario, seed)


ROUTES = {
    "/api/options": lambda query: options(),
    "/api/run": run_from_query,
    "/api/evidence": lambda query: {"calibration": calibration(), "repeated": repeated()},
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlparse(self.path)
        if url.path in ROUTES:
            try:
                self.reply_json(200, ROUTES[url.path](parse_qs(url.query)))
            except BadRequest as problem:
                self.reply_json(400, {"error": str(problem)})
            return
        file = STATIC / (url.path.lstrip("/") or "index.html")
        if file.parent != STATIC or file.suffix not in TYPES or not file.is_file():
            self.reply_json(404, {"error": "Not found."})
            return
        self.reply(200, TYPES[file.suffix], file.read_bytes())

    def reply_json(self, status: int, body: dict) -> None:
        self.reply(status, "application/json", json.dumps(body).encode())

    def reply(self, status: int, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


def start(port: int = 0) -> ThreadingHTTPServer:
    """Port 0 picks a free one. The socket is already listening when this returns."""
    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main() -> None:
    parser = argparse.ArgumentParser(description="Open A/B Testing in your browser.")
    parser.add_argument("--port", type=int, default=0, help="default: any free port")
    parser.add_argument("--no-open", action="store_true", help="do not open a browser")
    args = parser.parse_args()
    server = start(args.port)
    link = f"http://127.0.0.1:{server.server_port}/"
    print(f"A/B Testing is running at {link}  (Ctrl+C to stop)", flush=True)
    if not args.no_open:
        webbrowser.open(link)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
