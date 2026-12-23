#!/usr/bin/env python3
"""Offline safety tests for bridge.py. No PS5 required."""
import importlib.util
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path

spec = importlib.util.spec_from_file_location("bridge", Path(__file__).with_name("bridge.py"))
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

class BridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = "http://127.0.0.1:%d" % cls.httpd.server_port

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def post(self, path, confirm=None, origin=True):
        headers = {"X-PS5-IP": "192.168.1.42"}
        if confirm:
            headers["X-PS5-Control-Confirm"] = confirm
        if origin:
            headers["Origin"] = self.base
        req = Request(self.base + path, data=b"", headers=headers, method="POST")
        try:
            with urlopen(req, timeout=2) as resp:
                return resp.status, json.load(resp)
        except HTTPError as exc:
            return exc.code, json.load(exc)

    def test_denies_wrong_origin(self):
        status, _ = self.post("/api/actions/repair-orbit", "repair-orbit", False)
        self.assertEqual(status, 403)

    def test_denies_missing_confirmation(self):
        status, _ = self.post("/api/actions/repair-orbit")
        self.assertEqual(status, 403)

    def test_denies_arbitrary_action(self):
        status, _ = self.post("/api/actions/delete-all", "delete-all")
        self.assertEqual(status, 405)

    def test_private_ip(self):
        self.assertTrue(bridge.private_ip("192.168.1.42"))
        self.assertFalse(bridge.private_ip("8.8.8.8"))
        self.assertFalse(bridge.private_ip("127.0.0.1"))

    def test_orbit_existing_is_noop(self):
        calls = []
        def fake(ip, port, endpoint, payload=None):
            calls.append(endpoint)
            if endpoint.endswith("version"):
                obj = {"status": 0, "api_version": 1, "capabilities": ["list_images","list_games","add_manual_source","rescan"]}
            elif endpoint.endswith("games"):
                obj = {"status": 0, "games": [{"title_id": "PPSA99177"}]}
            else:
                raise AssertionError("Must not modify existing game")
            return 200, json.dumps(obj).encode()
        bridge.LAST_REPAIR[0] = 0
        with patch.object(bridge, "downstream", side_effect=fake):
            status, body = self.post("/api/actions/repair-orbit", "repair-orbit")
        self.assertEqual(status, 200)
        self.assertTrue(body["skipped"])
        self.assertEqual(calls, ["/api/v1/version","/api/v1/games"])

    def test_missing_image_rejected_without_writes(self):
        calls = []
        def fake(ip, port, endpoint, payload=None):
            calls.append(endpoint)
            if endpoint.endswith("version"):
                obj={"status":0,"api_version":1,"capabilities":["list_images","list_games","add_manual_source","rescan"]}
            elif endpoint.endswith("games"):
                obj={"status":0,"games":[]}
            elif endpoint.endswith("images"):
                obj={"status":0,"images":[]}
            else:
                raise AssertionError("No writes expected")
            return 200, json.dumps(obj).encode()
        bridge.LAST_REPAIR[0] = 0
        with patch.object(bridge, "downstream", side_effect=fake):
            status, _ = self.post("/api/actions/repair-orbit", "repair-orbit")
        self.assertEqual(status, 409)
        self.assertNotIn("/api/v1/manual/add", calls)

    def test_exact_image_action_and_throttle(self):
        calls = []
        def fake(ip, port, endpoint, payload=None):
            calls.append((endpoint,payload))
            objs = {
                "/api/v1/version":{"status":0,"api_version":1,"capabilities":["list_images","list_games","add_manual_source","rescan"]},
                "/api/v1/games":{"status":0,"games":[]},
                "/api/v1/images":{"status":0,"images":[{"path":"/data/homebrew/PPSA99177.ffpkg","complete":True,"source_available":True}]},
                "/api/v1/manual/add":{"status":0},
                "/api/v1/scan":{"status":0}}
            return 200, json.dumps(objs[endpoint]).encode()
        bridge.LAST_REPAIR[0]=0
        with patch.object(bridge,"downstream",side_effect=fake):
            status,body=self.post("/api/actions/repair-orbit","repair-orbit")
            status2,_=self.post("/api/actions/repair-orbit","repair-orbit")
        self.assertEqual(status,200)
        self.assertEqual(status2,429)
        self.assertEqual(calls[-2],("/api/v1/manual/add",{"path":"/data/homebrew/PPSA99177.ffpkg"}))
        self.assertEqual(calls[-1],("/api/v1/scan",{"reset_attempts":False}))

if __name__ == "__main__":
    unittest.main()
