#!/usr/bin/env python3
"""iPhone/iSH companion sender for an ALREADY ACTIVE PS5 14.00 Kraken ELF loader.

Requires: iPhone and PS5 on same LAN, iSH app, Python 3, active TCP 9021.
No jailbreak exploit is run. Sends upstream kstuff P3, then AniketosHEN 2.1
as raw TCP ELFs, mirroring MotoSquid host.py payload order. Never auto-retries.
"""
import argparse
import hashlib
import ipaddress
import os
from pathlib import Path
import socket
import sys
import tempfile
import time
import urllib.request

UPSTREAM = "c61f6c5daa5bfc9ac80698b41afa15e2d5977fde"
BASE = "https://raw.githubusercontent.com/MotoSquid/PS5-Kraken-Jailbreak/" + UPSTREAM
KSTUFF = (BASE + "/artifacts/kstuff/kstuff-ng-14.00-notf-fpkgp2-p3.elf",
          2073600, "86ef057dfb1bbd787b0c8e8e9d388bb48a9a5ed6f142172c64031a5ba8cdd0d5")
HEN = ("https://bobbypokemon24.github.io/kraken/bootstrapper.elf",
       43385608, "9649e776996b52f683e9529be6c2aadd2813a4659d31de5ad98b6b33867604ea")
PORT = 9021


def log(message):
    print(message, flush=True)


def port_open(ip, port, timeout=3):
    try:
        with socket.create_connection((ip, port), timeout=timeout):
            return True
    except OSError:
        return False


def fetch_verified(url, expected_bytes, expected_hash, destination):
    log("Downloading and verifying " + destination.name + "...")
    req = urllib.request.Request(url, headers={"User-Agent": "Kraken-iPhone-HEN-Sender/1.0"})
    digest = hashlib.sha256()
    total = 0
    temp = destination.with_suffix(".part")
    try:
        with urllib.request.urlopen(req, timeout=45) as response, open(temp, "wb") as out:
            while True:
                chunk = response.read(256 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > expected_bytes:
                    raise ValueError("Download exceeds expected file size")
                digest.update(chunk)
                out.write(chunk)
        if total != expected_bytes or digest.hexdigest() != expected_hash:
            raise ValueError("Payload size/SHA256 mismatch; refusing to send")
        os.replace(temp, destination)
        log("Verified %d bytes, SHA256 %s" % (total, expected_hash[:16] + "..."))
    finally:
        if temp.exists():
            temp.unlink()


def send_raw(ip, path, name, seconds=16):
    log("Sending %s (%d bytes) to %s:9021..." % (name, path.stat().st_size, ip))
    with socket.create_connection((ip, PORT), timeout=10) as sock:
        sock.settimeout(15)
        with open(path, "rb") as source:
            while True:
                chunk = source.read(128 * 1024)
                if not chunk:
                    break
                sock.sendall(chunk)
        log("%s: bytes sent. Reading loader response..." % name)
        sock.settimeout(0.7)
        deadline = time.monotonic() + seconds
        text_output = ""
        while time.monotonic() < deadline:
            try:
                data = sock.recv(4096)
            except socket.timeout:
                continue
            except ConnectionResetError:
                break
            if not data:
                break
            text_output += data.decode("utf-8", "replace")
            if len(text_output) > 16000:
                text_output = text_output[-16000:]
            if name == "kstuff" and ("FPKG patch installed" in text_output or
                                    "Successfully patched SceShellUI" in text_output):
                break
            if name == "HEN" and ("boot step: done" in text_output or
                                  "welcome to AniketosHEN" in text_output):
                break
        if text_output.strip():
            log("--- Console loader response ---")
            log(text_output[-3500:])
            log("--- End loader response ---")
        return text_output


def main():
    parser = argparse.ArgumentParser(description="Send Kraken kstuff + HEN from iPhone over raw TCP to an already-jailbroken PS5 14.00")
    parser.add_argument("ps5_ip", nargs="?", help="PS5 LAN IPv4 address (from Settings > Network)")
    parser.add_argument("--hen-only", action="store_true",
                        help="Skip kstuff ONLY if it is already installed this boot")
    args = parser.parse_args()
    ip = args.ps5_ip or input("PS5 local IPv4 address: ").strip()
    try:
        ip_obj = ipaddress.IPv4Address(ip)
        if not ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local:
            raise ValueError("Expected an ordinary private LAN address")
    except ValueError:
        parser.error("Use the PS5's private Wi-Fi/LAN IPv4 address, e.g. 192.168.1.55")
    ip = str(ip_obj)
    log("Checking HEN status and existing jailbreak on %s..." % ip)
    if port_open(ip, 5055, 1.5) or port_open(ip, 9048, 1.5):
        log("HEN already appears active (5055/9048). Nothing was sent.")
        return 0
    if not port_open(ip, PORT, 3):
        log("ERROR: TCP 9021 is closed/unreachable. The jailbreak ELF loader is not running or Wi-Fi/LAN access is blocked.")
        log("Do NOT rerun the jailbreak just to clear this error; confirm whether your existing exploit loaded elfldr.")
        return 2
    log("TCP 9021 reachable. WARNING: experimental 14.00 payloads can crash the console or cause data loss.")
    log("Close User's Guide on the PS5 and return to Home BEFORE loading HEN.")
    confirm = input("PS5 is on Home, important data backed up, send payloads? Type SEND: ").strip()
    if confirm != "SEND":
        log("Cancelled. No payload was sent.")
        return 0
    with tempfile.TemporaryDirectory(prefix="kraken-iphone-") as folder:
        directory = Path(folder)
        if not args.hen_only:
            kstuff_path = directory / "kstuff.elf"
            fetch_verified(*KSTUFF, kstuff_path)
        hen_path = directory / "bootstrapper.elf"
        fetch_verified(*HEN, hen_path)
        if not args.hen_only:
            send_raw(ip, kstuff_path, "kstuff", 12)
            log("Waiting briefly for kstuff to initialize...")
            time.sleep(3)
            if not port_open(ip, PORT, 3):
                log("ERROR: ELF loader closed after kstuff. HEN NOT sent.")
                return 3
        output = send_raw(ip, hen_path, "HEN", 30)
    if "boot step: done" in output or "welcome to AniketosHEN" in output:
        log("HEN startup log reported success. Verify Toolbox on PS5 Home.")
    else:
        log("ELF sent; HEN runtime NOT confirmed. Check Home/Toolbox; do not spam reload.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, TimeoutError, ValueError, urllib.error.URLError) as e:
        log("ERROR: " + str(e))
        log("No automatic retries. Check network, payload hashes, and PS5 state.")
        sys.exit(1)
