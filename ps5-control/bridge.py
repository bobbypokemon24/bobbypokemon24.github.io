#!/usr/bin/env python3
"""PS5 Control Center v0.4. Local-only, opt-in library rescan.
Python standard library only. Never routes arbitrary API calls.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs, urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError
import argparse
import ipaddress
import json
import pathlib
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent
PORTS = {"hen": 5055, "shadow": 10101, "orbit": 34177}
GET_ALLOW = {"hen": {"/api/v1/health", "/api/v1/payloads"},
             "orbit": {"/api/v1/system"}}
TEXT_ALLOW = {"/data/kstuff_p3.log", "/data/shadowmount/config.ini",
              "/data/shadowmount/debug.log"}
DIR_ALLOW = {"/data/homebrew", "/data/Homebrew"}
SHADOW_READ = {"/api/v1/version", "/api/v1/settings", "/api/v1/images",
               "/api/v1/games", "/api/v1/debug-log"}
LOCK = threading.Lock()
LAST_SCAN = [0.]

def private_ip(value):
    try:
        ip = ipaddress.ip_address(value)
        return ip.version == 4 and ip.is_private and not ip.is_link_local and not ip.is_loopback
    except ValueError:
        return False

def downstream(ip, port, path, payload=None):
    data = None if payload is None else json.dumps(payload, separators=(",", ":")).encode()
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = Request("http://%s:%d%s" % (ip, port, path), data=data, headers=headers,
                  method="POST" if data is not None else "GET")
    try:
        with urlopen(req, timeout=6) as resp:
            raw = resp.read(524289)
            if len(raw) > 524288:
                raise ValueError("Response too large")
            return resp.status, raw
    except HTTPError as err:
        return err.code, err.read(2048)

class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data, kind="application/json; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def fail(self, code, msg):
        self.reply(code, json.dumps({"error": msg}).encode())

    def target(self):
        ip = self.headers.get("X-PS5-IP", "192.168.1.42")
        if not private_ip(ip):
            raise ValueError("Private PS5 IPv4 address required")
        return ip

    def do_GET(self):
        parsed = urlsplit(self.path)
        if parsed.path in ("/", "/index.html"):
            file = ROOT / "index.html"
            if not file.is_file():
                return self.fail(404, "index.html not present")
            return self.reply(200, file.read_bytes(), "text/html; charset=utf-8")
        bits = parsed.path.split("/", 3)
        if len(bits) != 4 or bits[1] != "api":
            return self.fail(404, "Unknown endpoint")
        service, endpoint = bits[2], "/" + bits[3]
        if service not in PORTS:
            return self.fail(404, "Unknown service")
        try:
            if service == "shadow":
                if endpoint not in SHADOW_READ:
                    return self.fail(403, "Not an allowed read operation")
                data = {"max_bytes": 131072} if endpoint.endswith("/debug-log") else {}
                status, raw = downstream(self.target(), PORTS[service], endpoint, data)
                return self.reply(status, raw)
            if service == "hen" and endpoint in ("/api/v1/files/text", "/api/v1/files/list"):
                paths = parse_qs(parsed.query).get("path", [])
                allowed = TEXT_ALLOW if endpoint.endswith("/text") else DIR_ALLOW
                if len(paths) != 1 or paths[0] not in allowed:
                    return self.fail(403, "File or directory not allowlisted")
                params = {"path": paths[0]}
                if endpoint.endswith("/text"):
                    params["max"] = 262144 if paths[0].endswith("debug.log") else 65536
                endpoint += "?" + urlencode(params)
            elif endpoint not in GET_ALLOW.get(service, set()):
                return self.fail(403, "Not an allowed read operation")
            status, raw = downstream(self.target(), PORTS[service], endpoint)
            return self.reply(status, raw)
        except Exception as err:
            return self.fail(502, str(err))

    def do_POST(self):
        if self.path != "/api/actions/rescan":
            return self.fail(405, "Action not allowed")
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin", "")
        expected = "http://127.0.0.1:%d" % self.server.server_port
        # Write actions are only enabled on the phone's own localhost.
        if self.server.server_address[0] != "127.0.0.1":
            return self.fail(403, "LAN mode is read-only")
        if self.client_address[0] != "127.0.0.1" or host != "127.0.0.1:%d" % self.server.server_port or origin != expected:
            return self.fail(403, "Local browser origin required")
        if self.headers.get("X-PS5-Control-Confirm") != "rescan":
            return self.fail(403, "Explicit confirmation missing")
        if self.headers.get("Content-Length") != "0":
            return self.fail(400, "Body must be empty")
        try:
            ip = self.target()
        except ValueError as err:
            return self.fail(400, str(err))
        with LOCK:
            if time.monotonic() - LAST_SCAN[0] < 30:
                return self.fail(429, "Rescan recently requested; check the library")
            # Verify the matching ShadowMountPlus API before sending the action.
            try:
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/version", {})
                obj = json.loads(raw)
                if status != 200 or obj.get("status") != 0 or obj.get("api_version") != 1:
                    return self.fail(409, "ShadowMountPlus v1 API not verified")
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/scan", {"reset_attempts": False})
                obj = json.loads(raw)
                if status != 200 or obj.get("status") != 0:
                    return self.fail(502, "ShadowMountPlus scan failed: " + str(obj.get("error", status)))
                LAST_SCAN[0] = time.monotonic()
                return self.reply(200, json.dumps({"ok": True, "message": "Library rescan requested. No services restarted."}).encode())
            except Exception as err:
                return self.fail(502, str(err))

    def do_PUT(self): self.fail(405, "Not allowed")
    def do_PATCH(self): self.fail(405, "Not allowed")
    def do_DELETE(self): self.fail(405, "Not allowed")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--bind", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    print("Dashboard: http://127.0.0.1:%d" % args.port, flush=True)
    if args.bind != "127.0.0.1":
        print("LAN mode is read-only. Never expose this server to the internet.", flush=True)
    ThreadingHTTPServer((args.bind, args.port), Handler).serve_forever()
