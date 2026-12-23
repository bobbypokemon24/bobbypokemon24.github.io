#!/usr/bin/env python3
"""Read-only bridge for PS5 Control Center. Python standard library only."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen
import argparse
import ipaddress
import json
from pathlib import Path

PORTS = {"hen": 5055, "shadow": 10101, "orbit": 34177}
ALLOW = {"hen": {"/api/v1/health", "/api/v1/payloads"}, "shadow": {"/api/v1/health"}, "orbit": {"/api/v1/system"}}
HOME = Path(__file__).resolve().parent

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, content, typ="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            f = HOME / "index.html"
            if not f.is_file():
                return self.reply(404, b'{"error":"index.html missing"}')
            return self.reply(200, f.read_bytes(), "text/html; charset=utf-8")
        tokens = path.split("/", 3)
        if len(tokens) != 4 or tokens[1] != "api" or tokens[2] not in PORTS:
            return self.reply(404, b'{"error":"Unsupported endpoint"}')
        service = tokens[2]
        endpoint = "/" + tokens[3]
        allowed_text = {"/data/kstuff_p3.log", "/data/shadowmount/config.ini", "/data/shadowmount/debug.log"}
        allowed_dirs = {"/data/homebrew", "/data/Homebrew"}
        params = parse_qs(parsed.query)
        if service == "hen" and endpoint == "/api/v1/files/list":
            names = params.get("path", [])
            if len(names) != 1 or names[0] not in allowed_dirs:
                return self.reply(403, b'{"error":"Directory not allowed"}')
            endpoint += "?" + urlencode({"path": names[0]})
        elif service == "hen" and endpoint == "/api/v1/files/text":
            names = params.get("path", [])
            if len(names) != 1 or names[0] not in allowed_text:
                return self.reply(403, b'{"error":"File not allowed"}')
            endpoint += "?" + urlencode({"path": names[0], "max": 262144 if names[0].endswith("debug.log") else 65536})
        elif endpoint not in ALLOW[service]:
            return self.reply(403, b'{"error":"Read endpoint not allowed"}')
        host = self.headers.get("X-PS5-IP", "192.168.1.42")
        try:
            ip = ipaddress.ip_address(host)
            if ip.version != 4 or not ip.is_private or ip.is_loopback or ip.is_link_local:
                raise ValueError("Only private LAN IPv4 addresses are accepted")
            url = "http://%s:%d%s" % (host, PORTS[service], endpoint)
            req = Request(url, headers={"Accept": "application/json"})
            with urlopen(req, timeout=4) as response:
                data = response.read(524289)
                if len(data) > 524288:
                    raise ValueError("Response too large")
                self.reply(response.status, data)
        except Exception as exc:
            self.reply(502, json.dumps({"error": str(exc)}).encode())

    def do_POST(self):
        self.reply(405, b'{"error":"Read-only bridge"}')
    do_PUT = do_PATCH = do_DELETE = do_POST

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    print("Dashboard: http://127.0.0.1:%d" % args.port, flush=True)
    if args.bind != "127.0.0.1":
        print("LAN mode has no login. Only use on a private trusted network.", flush=True)
    ThreadingHTTPServer((args.bind, args.port), Handler).serve_forever()
