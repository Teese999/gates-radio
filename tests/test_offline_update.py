"""Проверки комплекта OTA без запросов к настоящей плате."""
import importlib.util
import io
from contextlib import redirect_stdout
from pathlib import Path
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "firmware/bench-5v/update.py"
spec = importlib.util.spec_from_file_location("gate_update", SCRIPT)
ota = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ota)


class OfflineUpdate(unittest.TestCase):
    def setUp(self):
        self.board = dict(board="gate-5v", firmware="v1.0", bootId=17, keyCount=2, cc1101Initialized=True)
        self.active = False
        self.learning = False
        self.posts = []
        self.after_count = 2
        self.lost_reply = False
        self.perf80 = False
        self.limits = (10, 10)

    def request(self, path, body=None, headers=None):
        if body is not None:
            self.posts.append(path)
            self.assertEqual(path, "ota/firmware")
            boundary = headers["Content-Type"].split("boundary=")[1].encode()
            self.assertIn(b'name="update"; filename="firmware.bin"', body)
            payload = body.split(b"\r\n\r\n", 1)[1]
            self.assertEqual(payload, ota.image(self.perf80) + b"\r\n--" + boundary + b"--\r\n")
            self.board.update(firmware=ota.PERF80_VERSION if self.perf80 else ota.VERSION, bootId=18, keyCount=self.after_count)
            if self.lost_reply:
                raise ConnectionResetError()
            return {"success": True}
        return {
            "system/info": self.board.copy(),
            "gate/status": {"phase": "opening" if self.active else "stopped", "ready": True},
            "keys/status": {"learningMode": self.learning},
            "gate/config": {"openDuration": self.limits[0], "closeDuration": self.limits[1]},
        }[path]

    def perform(self):
        with patch.object(ota, "api", self.request), patch.object(ota.time, "sleep"), redirect_stdout(io.StringIO()):
            ota.update(ota.image(self.perf80), self.perf80)

    def test_perf80_from_previous_versions_and_no_implicit_downgrade(self):
        for initial in ("v1.0", "v1.1.0-F", "v1.1.0-P80", ota.VERSION):
            with self.subTest(initial=initial):
                self.posts.clear()
                self.board.update(firmware=initial, bootId=17)
                self.perf80 = True
                self.perform()
                self.perform()
                self.assertEqual(self.board["firmware"], ota.PERF80_VERSION)
                self.perf80 = False
                with self.assertRaisesRegex(ValueError, "Несовместимая"):
                    self.perform()
                self.assertEqual(self.posts, ["ota/firmware"])

    def test_migration_and_later_panel_changes(self):
        self.perf80 = True
        self.board.update(firmware="v1.1.0-P80")
        self.limits = (17, 14)
        with self.assertRaisesRegex(ValueError, "10 с"):
            self.perform()
        self.limits = (12, 9)
        self.perform()
        self.assertEqual(self.posts, ["ota/firmware"])
        self.limits = (0, 61)
        with self.assertRaisesRegex(ValueError, "лимиты"):
            self.perform()

    def test_previous_perf80_cannot_receive_f(self):
        self.board.update(firmware="v1.1.0-P80")
        with self.assertRaisesRegex(ValueError, "Несовместимая"):
            self.perform()
        self.assertEqual(self.posts, [])

    def test_application_once_even_if_reply_is_lost(self):
        self.lost_reply = True
        self.perform()
        self.perform()
        self.assertEqual(self.posts, ["ota/firmware"])

    def test_block_incompatible_or_busy_target(self):
        for board, active, learning in [("legacy", False, False), ("gate-5v", True, False), ("gate-5v", False, True)]:
            self.board["board"] = board
            self.active, self.learning = active, learning
            with self.assertRaises(ValueError):
                self.perform()
        self.assertEqual(self.posts, [])

    def test_key_count_is_verified(self):
        self.after_count = 0
        with self.assertRaisesRegex(ValueError, "ключей"):
            self.perform()
        self.assertEqual(self.posts, ["ota/firmware"])

    def test_reject_modified_image(self):
        with patch.object(Path, "read_bytes", return_value=ota.image()[:-1]):
            with self.assertRaisesRegex(ValueError, "сумма"):
                ota.image()
