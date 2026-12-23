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
               "/api/v1/games", "/api/v1/debug-log", "/api/v1/manual/list"}
LOCK = threading.Lock()
LAST_SCAN = [0.]
LAST_REPAIR = [0.]
ORBIT_IMAGE_PATHS = {"/data/homebrew/PPSA99177.ffpkg", "/data/Homebrew/PPSA99177.ffpkg"}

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
        if self.path not in ("/api/actions/rescan", "/api/actions/repair-orbit"):
            return self.fail(405, "Action not allowed")
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin", "")
        expected = "http://127.0.0.1:%d" % self.server.server_port
        if self.server.server_address[0] != "127.0.0.1":
            return self.fail(403, "LAN mode is read-only")
        if self.client_address[0] != "127.0.0.1" or host != "127.0.0.1:%d" % self.server.server_port or origin != expected:
            return self.fail(403, "Local browser origin required")
        action = "repair-orbit" if self.path.endswith("/repair-orbit") else "rescan"
        if self.headers.get("X-PS5-Control-Confirm") != action:
            return self.fail(403, "Explicit confirmation missing")
        if self.headers.get("Content-Length") != "0":
            return self.fail(400, "Body must be empty")
        try:
            ip = self.target()
        except ValueError as err:
            return self.fail(400, str(err))
        with LOCK:
            throttle = LAST_REPAIR if action == "repair-orbit" else LAST_SCAN
            if throttle[0] > 0 and time.monotonic() - throttle[0] < 45:
                return self.fail(429, "Action recently requested; check status before retrying")
            try:
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/version", {})
                info = json.loads(raw)
                caps = info.get("capabilities", [])
                if status != 200 or info.get("status") != 0 or info.get("api_version") != 1:
                    return self.fail(409, "ShadowMountPlus API v1 not verified")
                if action == "rescan":
                    if "rescan" not in caps:
                        return self.fail(409, "Rescan not supported by this ShadowMountPlus build")
                    status, raw = downstream(ip, PORTS["shadow"], "/api/v1/scan", {"reset_attempts": False})
                    result = json.loads(raw)
                    if status != 200 or result.get("status") != 0:
                        return self.fail(502, "Rescan failed: " + str(result.get("error", status)))
                    throttle[0] = time.monotonic()
                    return self.reply(200, json.dumps({"ok": True, "message": "Library rescan queued. Working payloads were not restarted."}).encode())

                # Only repair the known Orbit Store image. Never infer or choose
                # an arbitrary title path, and never mutate a registered game.
                if not {"list_images", "list_games", "add_manual_source", "rescan"}.issubset(set(caps)):
                    return self.fail(409, "Required ShadowMountPlus capabilities unavailable")
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/games", {})
                games = json.loads(raw)
                if status != 200 or games.get("status") != 0:
                    return self.fail(502, "Game inventory not available")
                if any(item.get("title_id") == "PPSA99177" for item in games.get("games", [])):
                    return self.reply(200, json.dumps({"ok": True, "skipped": True, "message": "Orbit Store already appears in the library; skipped registration."}).encode())
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/images", {})
                images = json.loads(raw)
                if status != 200 or images.get("status") != 0:
                    return self.fail(502, "Image inventory not available")
                matches = [item.get("path") for item in images.get("images", [])
                           if item.get("path") in ORBIT_IMAGE_PATHS
                           and item.get("source_available", True) is not False
                           and item.get("complete", True) is not False]
                if len(matches) != 1:
                    return self.fail(409, "Orbit image not uniquely detected in supported Homebrew paths; no changes made")
                exact_path = matches[0]
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/manual/add", {"path": exact_path})
                added = json.loads(raw)
                if status != 200 or added.get("status") != 0:
                    return self.fail(502, "Orbit source registration failed: " + str(added.get("error", status)))
                throttle[0] = time.monotonic()
                status, raw = downstream(ip, PORTS["shadow"], "/api/v1/scan", {"reset_attempts": False})
                scan = json.loads(raw)
                if status != 200 or scan.get("status") != 0:
                    return self.reply(207, json.dumps({"ok": False, "partial": True, "message": "Orbit source added, but rescan failed. Open ShadowMountPlus and rescan manually."}).encode())
                LAST_SCAN[0] = time.monotonic()
                return self.reply(200, json.dumps({"ok": True, "path": exact_path, "message": "Orbit source added and a library rescan queued. Check PS5 Home after the scan."}).encode())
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
