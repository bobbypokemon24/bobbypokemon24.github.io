#!/usr/bin/env python3
"""Local PS5 User Guide HTTP proxy for an unrooted Android running Termux.

Only a request for manuals.playstation.net is replaced with a navigation page.
Other traffic is forwarded unchanged as an HTTP proxy, without decrypting TLS.
This is experimental on PS5 firmware 14.00, and is NOT a DNS server, jailbreak,
HEN loader, firmware-update blocker, or HTTPS certificate authority.
"""
from __future__ import annotations

import argparse
import html
import http.client
import ipaddress
import select
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

DESTINATION = "https://bobbypokemon24.github.io/kraken/"
MANUAL_HOSTS = {"manuals.playstation.net"}
HOP_HEADERS = {
    "connection", "proxy-connection", "proxy-authorization",
    "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
}
MAX_REQUEST_BODY = 1024 * 1024  # not intended for game downloads/uploads


def split_authority(authority: str, default_port: int) -> tuple[str, int]:
    parsed = urlsplit("//" + authority)
    if not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Invalid proxy host")
    port = parsed.port or default_port
    if not (1 <= port <= 65535):
        raise ValueError("Invalid proxy port")
    return parsed.hostname.lower().rstrip("."), port


def is_manual(hostname: str) -> bool:
    return hostname.lower().rstrip(".") in MANUAL_HOSTS


def navigation_html() -> bytes:
    url = html.escape(DESTINATION, quote=True)
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<meta http-equiv='refresh' content='0; url=" + url + "'>"
        "<title>Open private PS5 launcher</title></head>"
        "<body style='background:#141923;color:#eee;font:20px system-ui;padding:24px'>"
        "<h1>Your PS5 User Guide proxy is connected</h1>"
        "<p>This is a navigation page, not an exploit or payload loader.</p>"
        "<p><a style='color:#98d8ff' href='" + url + "'>"
        "Open our Kraken launcher</a></p>"
        "<p>If this link does not open, the PS5 browser may block external navigation.</p>"
        "</body></html>"
    ).encode("utf-8")


class PS5Proxy(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"
    server_version = "PS5AndroidProxy/0.1"

    def log_message(self, fmt: str, *args: object) -> None:
        # Only log the request summary; avoid recording PSN credentials or bodies.
        sys.stdout.write("[%s] %s %s\n" % (
            self.log_date_time_string(), self.client_address[0], fmt % args
        ))
        sys.stdout.flush()

    def _authorized(self) -> bool:
        ip = ipaddress.ip_address(self.client_address[0])
        allowed = ipaddress.ip_address(self.server.allowed_client)
        if ip != allowed:
            self.send_error(403, "Device not authorized for local proxy")
            return False
        return True

    def _manual_connect_redirect(self) -> None:
        """PS5Prxy-style HTTP redirect in response to the manual HTTPS CONNECT.

        The PS5 modal browser may follow this instead of initiating a TLS
        tunnel. Tested only at the HTTP protocol level, not on PS5 14.00.
        """
        destination = "http://%s:%d/landing" % (
            self.server.landing_ip, self.server.server_port
        )
        self.send_response(301, "Moved Permanently")
        self.send_header("Location", destination)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True

    def _landing(self) -> None:
        body = navigation_html()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        self.close_connection = True

    def do_CONNECT(self) -> None:
        if not self._authorized():
            return
        try:
            host, port = split_authority(self.path, 443)
        except ValueError:
            self.send_error(400, "Malformed CONNECT authority")
            return

        if is_manual(host) and port == 443:
            self.log_message("Intercepted User Guide CONNECT for %s", host)
            # PS5Prxy and PSDevWiki describe an ordinary HTTP 301 response
            # to HTTPS CONNECT, pointing at a non-TLS local landing page.
            self._manual_connect_redirect()
            return

        try:
            upstream = socket.create_connection((host, port), timeout=15)
        except OSError as exc:
            self.log_message("CONNECT upstream unavailable: %s", exc.__class__.__name__)
            self.send_error(502, "Upstream unavailable")
            return
        try:
            self.connection.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")
            self.close_connection = True
            self.connection.setblocking(False)
            upstream.setblocking(False)
            sockets = (self.connection, upstream)
            while True:
                ready, _, _ = select.select(sockets, (), (), 120)
                if not ready:
                    break
                for source in ready:
                    try:
                        data = source.recv(65536)
                        if not data:
                            return
                        destination = upstream if source is self.connection else self.connection
                        # sendall on a nonblocking socket can raise under backpressure;
                        # a failure here closes just this tunnel, never retries a payload.
                        destination.sendall(data)
                    except (OSError, ValueError):
                        return
        finally:
            upstream.close()

    def _http_request(self) -> None:
        if not self._authorized():
            return
        try:
            uri = urlsplit(self.path)
            if uri.scheme and uri.scheme.lower() != "http":
                raise ValueError("Only HTTP proxy requests are accepted")
            if uri.scheme:
                host, port = split_authority(uri.netloc, 80)
                path = uri.path or "/"
                if uri.query:
                    path += "?" + uri.query
            else:
                host, port = split_authority(self.headers.get("Host", ""), 80)
                path = self.path
        except ValueError:
            self.send_error(400, "Invalid HTTP proxy target")
            return

        if host == self.server.landing_ip and port == self.server.server_port:
            if path == "/landing" or path.startswith("/landing?"):
                self.log_message("Opened local User Guide landing page")
                self._landing()
            else:
                self.send_error(404, "Local proxy route not found")
            return
        if is_manual(host):
            self.log_message("Intercepted User Guide HTTP request")
            self._landing()
            return

        # A simple streaming forwarder for ordinary HTTP traffic.
        # No certificates are forged or HTTPS traffic intercepted.
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > MAX_REQUEST_BODY:
                self.send_error(413, "Body too large for this temporary proxy")
                return
            if "chunked" in self.headers.get("Transfer-Encoding", "").lower():
                self.send_error(501, "Chunked request bodies unsupported")
                return
            body = self.rfile.read(length) if length else None
            headers = {
                key: value for key, value in self.headers.items()
                if key.lower() not in HOP_HEADERS and key.lower() != "host"
            }
            headers["Host"] = host if port == 80 else "%s:%d" % (host, port)
            connection = http.client.HTTPConnection(host, port, timeout=20)
            try:
                connection.request(self.command, path, body=body, headers=headers)
                response = connection.getresponse()
                self.send_response(response.status, response.reason)
                for key, value in response.getheaders():
                    if key.lower() not in HOP_HEADERS:
                        self.send_header(key, value)
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    while True:
                        chunk = response.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
            finally:
                connection.close()
        except (ValueError, OSError, http.client.HTTPException) as exc:
            self.log_message("HTTP proxy upstream error: %s", type(exc).__name__)
            try:
                self.send_error(502, "Upstream proxy request failed")
            except OSError:
                pass

    def do_GET(self) -> None:
        self._http_request()

    def do_HEAD(self) -> None:
        self._http_request()

    def do_POST(self) -> None:
        self._http_request()

    def do_PUT(self) -> None:
        self._http_request()

    def do_DELETE(self) -> None:
        self._http_request()


class LocalProxyServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr: tuple[str, int], allowed_client: str, landing_ip: str):
        self.allowed_client = allowed_client
        self.landing_ip = landing_ip
        super().__init__(addr, PS5Proxy)


def main() -> None:
    parser = argparse.ArgumentParser(description="PS5 User Guide proxy on an Android (no root required)")
    parser.add_argument("--allow-ip", required=True, help="PS5 LAN IPv4 address (find in PS5 Connection Status)")
    parser.add_argument("--port", type=int, default=8080, help="Android proxy port; default 8080")
    parser.add_argument("--phone-ip", required=True,
                        help="Android Wi-Fi IPv4 address, for the local User Guide landing-page redirect")
    parser.add_argument("--bind", default="0.0.0.0", help="Listen IP; default all LAN interfaces")
    args = parser.parse_args()
    permitted = ipaddress.ip_address(args.allow_ip)
    phone = ipaddress.ip_address(args.phone_ip)
    if permitted.version != 4 or phone.version != 4:
        parser.error("Use IPv4 addresses for both PS5 and Android")
    if permitted == phone:
        parser.error("PS5 and Android must have different local IPv4 addresses")
    if not (1024 <= args.port <= 65535):
        parser.error("Use an unprivileged port between 1024 and 65535")
    with LocalProxyServer((args.bind, args.port), args.allow_ip, args.phone_ip) as server:
        print("Android PS5 proxy listening on %s:%d" % (args.bind, args.port))
        print("Only PS5 %s is authorized" % args.allow_ip)
        print("User Guide destination:", DESTINATION)
        print("Android landing page: http://%s:%d/landing" % (args.phone_ip, args.port))
        print("No DNS setting, payload, or PS5 firmware is changed by this program.")
        print("This is an experimental redirect; stop with Ctrl+C.")
        server.serve_forever(poll_interval=0.2)


if __name__ == "__main__":
    main()
