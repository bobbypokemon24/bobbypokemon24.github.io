#!/usr/bin/env python3
"""AniketosHEN-only Termux sender for PS5 14.00.
Requires the Kraken ELF loader and kstuff P3 already running in THIS boot.
Does not jailbreak, install kstuff, or prove HEN initialized.
No prompts; refuses to stack HEN when known services are reachable.
"""
import hashlib
import lzma
import socket
import sys
import time
import urllib.request

IP = sys.argv[1] if len(sys.argv) > 1 else "192.168.1.42"
PORT = 9021
URL = ("https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/"
       "main/artifacts/aniketoshen-1400/bootstrapper.elf.lzma")
# Validated against the previously retrieved/decompressed 43,385,608-byte ELF.
# The prior ARCHIVE_SHA was erroneously 63 characters long; do NOT use it.
ELF_SHA256 = "9649e776996b52f683e9529be6c2aadd2813a4659d31de5ad98b6b33867604ea"
MAX_ARCHIVE = 15_000_000
MAX_ELF = 60_000_000

def probe(port):
    try:
        with socket.create_connection((IP, port), timeout=2):
            return True
    except OSError:
        return False

def main():
    print("AniketosHEN-only sender | PS5", IP, flush=True)
    if not probe(PORT):
        sys.exit("STOP: ELF loader port 9021 is closed.")
    if any(probe(p) for p in (2121, 9048, 5055)):
        sys.exit("STOP: Existing FTP/HEN service detected. Nothing sent.")
    print("Requires kstuff P3 ALREADY loaded in this boot. Do not use after an uncertain HEN injection.", flush=True)
    req = urllib.request.Request(URL, headers={"User-Agent": "Termux-Kraken-HEN/2"})
    try:
        with urllib.request.urlopen(req, timeout=45) as response:
            if "html" in response.headers.get("Content-Type", "").lower():
                sys.exit("STOP: Received an HTML page, not the HEN archive.")
            packed = response.read(MAX_ARCHIVE + 1)
    except Exception as exc:
        sys.exit(f"STOP: Download failed: {type(exc).__name__}: {exc}")
    if len(packed) > MAX_ARCHIVE or len(packed) < 100_000:
        sys.exit("STOP: Archive size invalid. Nothing sent.")
    print(f"Archive downloaded: {len(packed):,} bytes; SHA256: {hashlib.sha256(packed).hexdigest()}", flush=True)
    try:
        decompressor = lzma.LZMADecompressor()
        payload = decompressor.decompress(packed, max_length=MAX_ELF + 1)
    except lzma.LZMAError as exc:
        sys.exit(f"STOP: Archive decompression failed: {exc}")
    if (len(payload) > MAX_ELF or not decompressor.eof or decompressor.unused_data
            or not payload.startswith(b"\x7fELF")):
        sys.exit("STOP: ELF format, size, or archive integrity invalid. Nothing sent.")
    digest = hashlib.sha256(payload).hexdigest()
    if digest != ELF_SHA256:
        sys.exit(f"STOP: ELF SHA256 mismatch ({digest}). Nothing sent.")
    print(f"Verified ELF: {len(payload):,} bytes", flush=True)
    sent = 0
    phase = "connecting"
    try:
        with socket.create_connection((IP, PORT), timeout=15) as sock:
            sock.settimeout(120)
            phase = "upload"
            view = memoryview(payload)
            prior = -1
            while sent < len(view):
                n = sock.send(view[sent:sent+262144])
                if n <= 0:
                    raise ConnectionError("Socket closed mid-upload")
                sent += n
                percent = sent * 100 // len(view)
                if percent // 10 > prior or sent == len(view):
                    print(f"Sent {percent}% ({sent:,}/{len(view):,} bytes)", flush=True)
                    prior = percent // 10
            print("SOCKET TRANSFER COMPLETE. This does NOT confirm HEN initialized.", flush=True)
            phase = "response"
            sock.settimeout(2)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                try:
                    chunk = sock.recv(4096)
                except socket.timeout:
                    continue
                if not chunk:
                    break
                print(chunk.decode("utf-8", "replace"), end="", flush=True)
    except OSError as exc:
        sys.exit(f"STOP: {phase} interrupted after {sent:,} bytes: {exc}\n"
                 "PS5 state unknown. Do NOT retry in same session.")
    print("\nPost-send port checks (not definitive proof):", flush=True)
    for port in (2121, 9048, 5055):
        print(f"{port}: {'OPEN' if probe(port) else 'closed'}", flush=True)
    print("Look for AniketosHEN in Settings. Do NOT reinject if startup is uncertain.", flush=True)

if __name__ == "__main__":
    main()
