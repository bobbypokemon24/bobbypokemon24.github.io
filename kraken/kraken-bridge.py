#!/usr/bin/env python3
"""Kraken 14.00 HEN LAN bridge: browser-driven raw TCP sender.
Termux: python3 kraken-bridge.py --fresh-boot  (ONLY after full PS5 restart)
Then open the printed http://PHONE_IP:8765/ URL from the PS5 launcher.
No root or third-party packages required. Does NOT perform the jailbreak.
"""
import argparse
import hashlib
import http.server
import ipaddress
import json
import lzma
import os
import socket
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

P3_URL = ("https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/"
          "c61f6c5daa5bfc9ac80698b41afa15e2d5977fde/"
          "artifacts/kstuff/kstuff-ng-14.00-notf-fpkgp2-p3.elf")
HEN_URL = ("https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/main/"
           "artifacts/aniketoshen-1400/bootstrapper.elf.lzma")
P3_SHA = "86ef057dfb1bbd787b0c8e8e9d388bb48a9a5ed6f142172c64031a5ba8cdd0d5"
HEN_ARCHIVE_SHA = "8ab044db0a5e0070859c6f6ffeac5622d914f8d57ecff4a283a0d0718f6535a9"
HEN_ELF_SHA = "9649e776996b52f683e9529be6c2aadd2813a4659d31de5ad98b6b33867604ea"
P3_SIZE = 2073600
HEN_ARCHIVE_SIZE = 7706731
HEN_ELF_SIZE = 43385608
STATE_FILE = Path.home() / ".kraken_hen_bridge_state.json"
lock = threading.RLock()
state = {"phase": "idle", "message": "Ready for a fresh jailbreak session.",
         "events": [], "last_heartbeat": 0.0, "attempted": False, "kstuff_ok": False}
PS5_IP = "192.168.1.42"

def log(phase, message):
    with lock:
        state["phase"] = phase
        state["message"] = message
        state["events"].append({"time": time.strftime("%H:%M:%S"), "phase": phase, "message": message})
        state["events"] = state["events"][-80:]
    print("[%s] %s: %s" % (time.strftime("%H:%M:%S"), phase, message), flush=True)

def probe(port, timeout=0.7):
    try:
        with socket.create_connection((PS5_IP, port), timeout=timeout):
            return True
    except OSError:
        return False

def download(url, expected_len, expected_sha):
    req = urllib.request.Request(url, headers={"User-Agent": "Kraken-LAN-Bridge/1.0"})
    with urllib.request.urlopen(req, timeout=45) as response:
        if "text/html" in response.headers.get("Content-Type", "").lower():
            raise ValueError("Server returned HTML, not a payload.")
        data = response.read(expected_len + 1)
    if len(data) != expected_len:
        raise ValueError("Size mismatch: got %d, expected %d" % (len(data), expected_len))
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected_sha:
        raise ValueError("SHA256 mismatch; refused transfer: %s" % actual)
    return data

def send_elf(data, label, read_seconds):
    log("transfer", "Connecting to loader for %s (%s bytes)" % (label, format(len(data), ",")))
    with socket.create_connection((PS5_IP, 9021), timeout=12) as sock:
        sock.settimeout(120)
        total = len(data)
        written = 0
        prev_pct = -1
        while written < total:
            n = sock.send(data[written:written + 262144])
            if n <= 0:
                raise ConnectionError("Loader closed connection during transfer")
            written += n
            pct = written * 100 // total
            if pct // 10 != prev_pct // 10:
                log("transfer", "%s sent %d%% (%s/%s bytes)" %
                    (label, pct, format(written, ","), format(total, ",")))
                prev_pct = pct
        log("transfer", "%s socket transfer complete; initialization is not confirmed" % label)
        sock.settimeout(0.8)
        end = time.monotonic() + read_seconds
        lines = []
        partial = b""
        while time.monotonic() < end:
            try:
                chunk = sock.recv(4096)
            except socket.timeout:
                continue
            if not chunk:
                break
            partial += chunk
            while b"\n" in partial:
                part, partial = partial.split(b"\n", 1)
                line = part.decode("utf-8", "replace").strip()
                if line:
                    lines.append(line)
                    log("output", label + ": " + line[:240])
                    if label == "kstuff" and ("FPKG patch installed successfully" in line
                                              or "already loaded" in line):
                        return lines
        return lines

def persist_attempt():
    # Tiny marker intentionally persists across bridge restarts; never clear
    # automatically after a transfer timeout or uncertain HEN state.
    STATE_FILE.write_text(json.dumps({"ps5_ip": PS5_IP, "attempted_at": time.time()}))

def is_attempted_on_disk():
    try:
        item = json.loads(STATE_FILE.read_text())
        return item.get("ps5_ip") == PS5_IP
    except (OSError, ValueError):
        return False

def worker():
    try:
        if not probe(9021):
            log("blocked", "Kraken ELF loader port 9021 is closed. Nothing sent.")
            return
        if probe(9048) or probe(5055) or probe(2121):
            log("blocked", "An existing HEN/FTP service may be active. Refusing to stack another HEN.")
            return
        if is_attempted_on_disk():
            log("blocked", "Previous attempt recorded. Restart PS5 fully and relaunch bridge with --fresh-boot.")
            return
        # The bridge cannot tell whether kstuff was loaded from a different
        # browser, phone or host. Ask the operator to start on a clean boot.
        persist_attempt()
        with lock:
            state["attempted"] = True
        log("download", "Downloading and verifying official Kraken kstuff P3")
        p3 = download(P3_URL, P3_SIZE, P3_SHA)
        lines = send_elf(p3, "kstuff", 12)
        if not any("FPKG patch installed successfully" in x or "already loaded" in x for x in lines):
            log("uncertain", "No kstuff success marker. HEN was NOT sent. Do not retry in this boot.")
            return
        with lock:
            state["kstuff_ok"] = True
        log("download", "kstuff marker received; downloading and verifying HEN bootstrapper")
        packed = download(HEN_URL, HEN_ARCHIVE_SIZE, HEN_ARCHIVE_SHA)
        elf = lzma.decompress(packed)
        if len(elf) != HEN_ELF_SIZE or not elf.startswith(b"\x7fELF") or hashlib.sha256(elf).hexdigest() != HEN_ELF_SHA:
            raise ValueError("HEN ELF size/signature/hash mismatch: nothing further sent")
        log("waiting_home", "Kstuff ready. PRESS PS TO RETURN HOME on the console; HEN sends when the browser stops polling.")
        deadline = time.monotonic() + 100
        while time.monotonic() < deadline:
            with lock:
                heartbeat = state["last_heartbeat"]
            if heartbeat and time.monotonic() - heartbeat >= 4.5:
                break
            time.sleep(0.3)
        else:
            log("blocked", "User's Guide did not go away. HEN NOT sent. Restart before retrying.")
            return
        if probe(9048) or probe(5055):
            log("live", "HEN service already found; no additional HEN payload sent.")
            return
        lines = send_elf(elf, "AniketosHEN", 12)
        log("booting", "HEN socket transfer complete. Waiting for real HEN services...")
        until = time.monotonic() + 40
        while time.monotonic() < until:
            if probe(9048) or probe(5055):
                log("live", "HEN service port is responding. Verify Toolbox in Settings.")
                return
            time.sleep(1)
        log("uncertain", "HEN did not expose 9048 or 5055. No automatic retry; restart PS5 before another attempt.")
    except Exception as exc:
        log("uncertain", "%s: %s. Nothing will be retried automatically." % (type(exc).__name__, exc))

PAGE = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kraken HEN Bridge</title><style>body{background:#10141c;color:#e9f5fb;font:16px system-ui;padding:18px;max-width:680px;margin:auto}button{padding:15px;background:#18566b;border:1px solid #65bce0;color:white;font-size:18px;border-radius:8px}button:disabled{opacity:.5}pre{background:#192634;white-space:pre-wrap;padding:12px;font-size:13px;border-radius:8px;max-height:45vh;overflow:auto}#phase{font-weight:bold;color:#9cd8fc}.warn{color:#ffc77a}</style></head><body><h1>Kraken · PS5 14.00</h1><p>LAN bridge to the official raw-TCP Kraken ELF loader. Jailbreak must already be successful. Pressing start runs verified kstuff P3, waits for Home, then starts AniketosHEN.</p><p class="warn">Experimental firmware-14.00 payloads can crash the PS5 or cause data loss. Never run another HEN or repeat an uncertain injection in the same boot.</p><button id="start">Load kstuff + HEN</button><p id="phase">Checking...</p><p id="msg"></p><p><strong>When you see 'PRESS PS TO RETURN HOME', close User's Guide.</strong> The bridge will continue on its own.</p><pre id="log"></pre><script>const b=document.getElementById('start'),p=document.getElementById('phase'),m=document.getElementById('msg'),out=document.getElementById('log');async function tick(){try{let r=await fetch('/api/status?ts='+Date.now());let s=await r.json();p.textContent=s.phase;m.textContent=s.message;b.disabled=s.attempted||s.phase!=='idle';out.textContent=s.events.map(x=>x.time+' '+x.phase+': '+x.message).join('\\n');fetch('/api/heartbeat',{method:'POST'}).catch(()=>{});}catch(e){p.textContent='Connection lost';}setTimeout(tick,1300)}b.onclick=async()=>{b.disabled=true;let r=await fetch('/api/start',{method:'POST'});if(!r.ok)m.textContent=await r.text();};tick();</script></body></html>"""

class Handler(http.server.BaseHTTPRequestHandler):
    def permitted(self):
        return self.client_address[0] in (PS5_IP, "127.0.0.1", "::1")
    def write(self, code, body, mime="text/plain"):
        payload = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(payload)
    def do_GET(self):
        if not self.permitted():
            return self.write(403, "Only the configured PS5 is allowed.")
        path = urlparse(self.path).path
        if path == "/":
            return self.write(200, PAGE, "text/html; charset=utf-8")
        if path == "/api/status":
            with lock:
                snapshot = {k: v for k, v in state.items() if k != "last_heartbeat"}
            return self.write(200, json.dumps(snapshot), "application/json")
        self.write(404, "Not found")
    def do_POST(self):
        if not self.permitted():
            return self.write(403, "Only the configured PS5 is allowed.")
        host = self.headers.get("Host", "")
        origin = self.headers.get("Origin")
        # Require a same-origin browser request. Some PS5 User's Guide builds
        # omit Origin on same-origin POSTs, in which case Fetch Metadata or a
        # same-origin Referer must be present. Never accept cross-site POSTs.
        expected = "http://" + host
        referer = self.headers.get("Referer", "")
        fetch_site = self.headers.get("Sec-Fetch-Site", "")
        if origin:
            if origin != expected:
                return self.write(403, "Wrong origin")
        elif fetch_site not in ("same-origin", "none") and not referer.startswith(expected + "/"):
            return self.write(403, "Browser origin could not be verified")
        path = urlparse(self.path).path
        if path == "/api/heartbeat":
            with lock:
                state["last_heartbeat"] = time.monotonic()
            return self.write(200, "OK")
        if path == "/api/start":
            with lock:
                if state["phase"] != "idle" or state["attempted"] or is_attempted_on_disk():
                    return self.write(409, "Previous attempt exists. Restart PS5 and bridge with --fresh-boot.")
                state["phase"] = "starting"
                state["last_heartbeat"] = time.monotonic()
            threading.Thread(target=worker, daemon=True).start()
            return self.write(202, "Started")
        self.write(404, "Not found")
    def log_message(self, fmt, *args):
        pass

def main():
    global PS5_IP
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ps5", default="192.168.1.42")
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--fresh-boot", action="store_true", help="Clear the prior attempt marker ONLY after full PS5 restart")
    args = p.parse_args()
    PS5_IP = args.ps5
    # Limit the LAN HTTP control server to an actual unicast address.
    ip=ipaddress.ip_address(PS5_IP)
    if ip.version != 4 or ip.is_multicast or ip.is_unspecified or ip.is_loopback:
        p.error("--ps5 must be a reachable IPv4 console address on your LAN")
    if args.fresh_boot:
        STATE_FILE.unlink(missing_ok=True)
    if is_attempted_on_disk():
        state.update(phase="blocked", message="Previous attempt exists. Restart PS5, then launch with --fresh-boot.", attempted=True)
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect((PS5_IP, 9021))
        lan_ip = sock.getsockname()[0]
        sock.close()
    except OSError:
        lan_ip = "PHONE_LAN_IP"
    print("Kraken bridge active: http://%s:%d/" % (lan_ip, args.port), flush=True)
    print("Open that URL in your PS5 browser after jailbreak. Keep Termux running.", flush=True)
    http.server.ThreadingHTTPServer(("0.0.0.0", args.port), Handler).serve_forever()

if __name__ == "__main__":
    main()
