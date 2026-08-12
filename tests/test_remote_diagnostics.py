#!/usr/bin/env python3
"""Приёмочные тесты диагностики на работающей плате Smart Gate."""

import json
import os
import unittest
from urllib.request import urlopen


BASE_URL = os.environ.get("SMART_GATE_URL")


def get_json(path: str) -> dict:
    with urlopen(f"{BASE_URL}{path}", timeout=5) as response:
        if response.status != 200:
            raise AssertionError(f"{path}: HTTP {response.status}")
        return json.load(response)


@unittest.skipUnless(BASE_URL, "задайте SMART_GATE_URL для живой платы")
class RemoteDiagnosticsTest(unittest.TestCase):
    def test_system_info_identifies_current_boot_and_reset_reason(self) -> None:
        info = get_json("/api/system/info")

        self.assertIs(type(info["bootId"]), int)
        self.assertIs(type(info["resetReasonCode"]), int)
        self.assertIs(type(info["resetReason"]), str)
        self.assertTrue(info["resetReason"])

    def test_cc1101_config_reports_a_truthful_initialization_result(self) -> None:
        config = get_json("/api/cc1101/config")

        self.assertIs(type(config["initialized"]), bool)
        self.assertIs(type(config["initError"]), int)
        self.assertIn(
            config["initStage"],
            {"not_started", "begin", "raw_config", "receive", "ready"},
        )
        expected_status = "active" if config["initialized"] else "error"
        self.assertEqual(config["status"], expected_status)

    def test_system_info_repeats_the_cc1101_snapshot(self) -> None:
        info = get_json("/api/system/info")
        config = get_json("/api/cc1101/config")

        self.assertEqual(info["cc1101Initialized"], config["initialized"])
        self.assertEqual(info["cc1101InitError"], config["initError"])
        self.assertEqual(info["cc1101InitStage"], config["initStage"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
