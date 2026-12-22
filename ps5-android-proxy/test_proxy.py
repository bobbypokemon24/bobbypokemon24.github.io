#!/usr/bin/env python3
"""Host-only smoke tests for the experimental Termux PS5 proxy.

No PS5, outside network, DNS, kernel code or jailbreak payload is touched.
"""
import http.client
import importlib.util
import pathlib
import socket
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


SPEC = importlib.util.spec_from_file_location(
    "android_ps5_proxy", pathlib.Path(__file__).with_name("server.py")
)
assert SPEC and SPEC.loader
proxy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(proxy)


class EchoHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = b"echo-local-ok"
        self.send_response(200)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class ProxyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.upstream = ThreadingHTTPServer(("127.0.0.1", 0), EchoHandler)
        cls.upstream_thread = threading.Thread(target=cls.upstream.serve_forever, daemon=True)
        cls.upstream_thread.start()
        cls.server = proxy.LocalProxyServer(("127.0.0.1", 0), "127.0.0.1", "127.0.0.1")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.upstream.shutdown()
        cls.upstream.server_close()

    def request(self, method, target, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=4)
        conn.request(method, target, headers=headers or {})
        response = conn.getresponse()
        result = (response.status, dict(response.getheaders()), response.read())
        conn.close()
        return result

    def test_only_target_user_guide_connect_is_redirected(self):
        status, headers, body = self.request("CONNECT", "manuals.playstation.net:443")
        self.assertEqual(status, 301)
        self.assertEqual(body, b"")
        self.assertEqual(
            headers["Location"],
            "http://127.0.0.1:%d/landing" % self.server.server_port,
        )
        self.assertEqual(headers["Connection"], "close")

    def test_http_manual_host_returns_navigation(self):
        status, headers, body = self.request(
            "GET", "http://manuals.playstation.net/document/en/ps5/index.html"
        )
        self.assertEqual(status, 200)
        self.assertIn(b"https://bobbypokemon24.github.io/kraken/", body)
        self.assertEqual(headers["Cache-Control"], "no-store, max-age=0")
        self.assertNotIn(b"<script", body.lower())

    def test_landing_page_only_one_route(self):
        host = "127.0.0.1:%d" % self.server.server_port
        status, headers, body = self.request(
            "GET", "http://%s/landing" % host
        )
        self.assertEqual(status, 200)
        self.assertIn(b"Open our Kraken launcher", body)
        status, headers, body = self.request(
            "GET", "http://%s/not-a-route" % host
        )
        self.assertEqual(status, 404)

    def test_outside_site_plain_http_forwarded(self):
        upstream_port = self.upstream.server_port
        status, _, body = self.request(
            "GET", "http://127.0.0.1:%d/test" % upstream_port
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, b"echo-local-ok")

    def test_wrong_client_denied(self):
        self.server.allowed_client = "192.168.1.250"
        try:
            status, _, _ = self.request("GET", "http://manuals.playstation.net/")
            self.assertEqual(status, 403)
        finally:
            self.server.allowed_client = "127.0.0.1"

    def test_no_payload_load_path_present(self):
        content = pathlib.Path(__file__).with_name("server.py").read_text()
        self.assertNotIn("/?uri=", content)
        self.assertNotIn("POST /hen", content)
        self.assertNotIn("9021", content)
        self.assertNotIn("subprocess", content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
