import argparse
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import subprocess
import threading
from pathlib import Path
from .client import Core

ASSETS = Path(__file__).with_name("assets")
ROUTES = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/touch.css": ("touch.css", "text/css; charset=utf-8"),
          "/touch.js": ("touch.js", "text/javascript; charset=utf-8")}


class Handler(BaseHTTPRequestHandler):
    def respond(self, head=False):
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host") != [host]:
            return self.send_error(403)
        path = self.path
        body = None
        if self.command == "POST":
            if path not in ("/command", "/power"):
                return self.send_error(404)
            if (self.headers.get_all("Origin") != ["http://" + host]
                    or self.headers.get("X-Resoneth") != "1"
                    or self.headers.get_content_type() != "application/json"):
                return self.send_error(403)
            length = self.headers.get("Content-Length", "")
            if (self.headers.get("Transfer-Encoding") or len(length) > 4
                    or not length.isdecimal() or not 0 < int(length) <= 1024):
                return self.send_error(400)
            body = self.rfile.read(int(length))
            if len(body) != int(length):
                return self.send_error(400)
        if path == "/power":
            if self.command != "POST":
                return self.send_error(405)
            try:
                payload = json.loads(body)
                if not isinstance(payload, dict) or set(payload) != {"action"} or payload["action"] not in ("poweroff", "reboot"):
                    return self.send_error(400)
            except (ValueError, TypeError, RecursionError):
                return self.send_error(400)
            if not self.server.power:
                return self.send_error(503)
            with self.server.power_lock:
                if self.server.power_pending:
                    return self.send_error(409)
                try:
                    self.server.power(payload["action"])
                except (OSError, subprocess.SubprocessError):
                    return self.send_error(503)
                self.server.power_pending = True
            data, mime = b'{"ok":true}', "application/json"
        elif path == "/healthz":
            data, mime = b'{"status":"ok"}', "application/json"
        elif path in ROUTES:
            name, mime = ROUTES[path]
            try:
                data = (ASSETS / name).read_bytes()
            except OSError:
                return self.send_error(503)
        elif body or path in ("/state", "/ambient") or path.startswith(("/cover/", "/photo/")):
            if not self.server.core:
                return self.send_error(503)
            try:
                status, mime, data = self.server.core.route(path, body)
            except (OSError, HTTPException, ValueError, TypeError, KeyError, RecursionError):
                return self.send_error(503)
            if status != 200:
                return self.send_error(status)
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'self'; script-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        if not head:
            self.wfile.write(data)

    def do_GET(self):
        self.respond()

    def do_HEAD(self):
        self.respond(head=True)

    def do_POST(self):
        self.respond()

    def log_request(self, *args):
        # Polling continuously must not write an access log to the SD card.
        pass

    def log_error(self, *args):
        pass

    def setup(self):
        self.request.settimeout(5)
        super().setup()


def make_server(port=8765, core=None, power=None):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.core = core
    server.power = power
    server.power_lock = threading.Lock()
    server.power_pending = False
    return server


def system_power(action):
    if action not in ("poweroff", "reboot"):
        raise ValueError("Invalid power action")
    subprocess.run(["/usr/bin/systemctl", "--no-ask-password", "--no-block", action], check=True, timeout=5)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    path = Path(__file__).with_name("connection.json")
    core = Core(json.loads(path.read_bytes()), Path("/var/cache/resoneth-touch/slide.json")) if path.exists() else None
    with make_server(args.port, core, system_power) as server:
        server.serve_forever()


if __name__ == "__main__":
    main()
