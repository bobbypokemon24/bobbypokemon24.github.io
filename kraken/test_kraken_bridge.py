#!/usr/bin/env python3
"""Offline regression tests for Kraken LAN bridge (no console or network needed)."""
import importlib.util
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).with_name("kraken-bridge.py")
spec = importlib.util.spec_from_file_location("kraken_bridge", MODULE_PATH)
bridge = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bridge)

class BridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.previous = bridge.STATE_FILE
        bridge.STATE_FILE = Path(self.tmp.name) / "attempt.json"
        bridge.state.clear()
        bridge.state.update(phase="idle", message="ready", events=[],
                            last_heartbeat=1.0, attempted=False, kstuff_ok=False)

    def tearDown(self):
        bridge.STATE_FILE = self.previous
        self.tmp.cleanup()

    def test_attempt_marker_persists(self):
        self.assertFalse(bridge.is_attempted_on_disk())
        bridge.persist_attempt()
        self.assertTrue(bridge.is_attempted_on_disk())

    def test_no_loader_means_no_transfer(self):
        with patch.object(bridge, "probe", return_value=False), \
             patch.object(bridge, "download") as download, \
             patch.object(bridge, "send_elf") as send:
            bridge.worker()
            download.assert_not_called()
            send.assert_not_called()
        self.assertEqual(bridge.state["phase"], "blocked")

    def test_live_hen_means_no_transfer(self):
        with patch.object(bridge, "probe", side_effect=lambda port,*a: port in (9021,9048)), \
             patch.object(bridge, "download") as download, \
             patch.object(bridge, "send_elf") as send:
            bridge.worker()
            download.assert_not_called()
            send.assert_not_called()
        self.assertEqual(bridge.state["phase"], "blocked")

    def test_damaged_archive_stops_before_kstuff(self):
        with patch.object(bridge, "probe", side_effect=lambda port,*a: port==9021), \
             patch.object(bridge, "download", side_effect=[b"p3", b"broken"]), \
             patch.object(bridge.lzma, "decompress", side_effect=ValueError("bad LZMA")), \
             patch.object(bridge, "send_elf") as send:
            bridge.worker()
            send.assert_not_called()
        self.assertEqual(bridge.state["phase"], "uncertain")

    def test_no_kstuff_marker_never_sends_hen(self):
        good_elf = b"\x7fELF" + b"x" * (bridge.HEN_ELF_SIZE-4)
        with patch.object(bridge, "probe", side_effect=lambda port,*a: port==9021), \
             patch.object(bridge, "download", side_effect=[b"p3", b"archive"]), \
             patch.object(bridge.lzma, "decompress", return_value=good_elf), \
             patch.object(bridge.hashlib, "sha256") as hash_mock, \
             patch.object(bridge, "send_elf", return_value=["loader started"]) as send:
            hash_mock.return_value.hexdigest.return_value=bridge.HEN_ELF_SHA
            bridge.worker()
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[1], "kstuff")
        self.assertEqual(bridge.state["phase"], "uncertain")
        self.assertFalse(bridge.state["kstuff_ok"])

    def test_clean_two_stage_sequence(self):
        good_elf = b"\x7fELF" + b"x" * (bridge.HEN_ELF_SIZE-4)
        sent=[]
        def fake_send(data, label, seconds):
            sent.append(label)
            return ["FPKG patch installed successfully"] if label=="kstuff" else ["boot step: done"]
        def fake_probe(port, *args):
            if port==9021:
                return True
            return port==9048 and len(sent)==2
        # Guide heartbeat is old enough to show Home, no delay required.
        with patch.object(bridge, "probe", side_effect=fake_probe), \
             patch.object(bridge, "download", side_effect=[b"p3", b"archive"]), \
             patch.object(bridge.lzma, "decompress", return_value=good_elf), \
             patch.object(bridge.hashlib, "sha256") as hash_mock, \
             patch.object(bridge, "send_elf", side_effect=fake_send):
            hash_mock.return_value.hexdigest.return_value=bridge.HEN_ELF_SHA
            bridge.worker()
        self.assertEqual(sent, ["kstuff", "AniketosHEN"])
        self.assertEqual(bridge.state["phase"], "live")

    def test_previous_attempt_blocks_second_run(self):
        bridge.persist_attempt()
        with patch.object(bridge, "probe", side_effect=lambda port,*a: port==9021), \
             patch.object(bridge, "download") as download:
            bridge.worker()
            download.assert_not_called()
        self.assertEqual(bridge.state["phase"], "blocked")

if __name__ == "__main__":
    unittest.main(verbosity=2)
