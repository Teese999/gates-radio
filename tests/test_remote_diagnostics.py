#!/usr/bin/env python3
"""Приёмочные тесты диагностики на работающей плате Smart Gate."""

import json
import os
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen


BASE_URL = os.environ.get("SMART_GATE_URL")


def get_json(path: str) -> dict:
    try:
        with urlopen(f"{BASE_URL}{path}", timeout=5) as response:
            if response.status != 200:
                raise AssertionError(f"{path}: HTTP {response.status}")
            return json.load(response)
    except HTTPError as error:
        raise AssertionError(f"{path}: HTTP {error.code}") from error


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

    def test_cc1101_uses_the_long_range_ook_receive_profile(self) -> None:
        config = get_json("/api/cc1101/config")

        self.assertAlmostEqual(config["bitRate"], 3.79372, places=4)
        self.assertAlmostEqual(config["rxBandwidth"], 270.833333, places=3)

    def test_system_info_repeats_the_cc1101_snapshot(self) -> None:
        info = get_json("/api/system/info")
        config = get_json("/api/cc1101/config")

        self.assertEqual(info["cc1101Initialized"], config["initialized"])
        self.assertEqual(info["cc1101InitError"], config["initError"])
        self.assertEqual(info["cc1101InitStage"], config["initStage"])

    def test_cc1101_diagnostics_exposes_the_last_capture_boundary(self) -> None:
        diagnostics = get_json("/api/cc1101/diagnostics")

        for field in (
            "totalEdges",
            "completedCaptures",
            "activePulses",
            "streamQueued",
            "streamOverruns",
            "filteredPulses",
            "sameLevelMerges",
            "shortPulseMerges",
            "decoderResets",
            "carrierSenseHighDataEdgeSamples",
            "carrierSenseObservedRises",
        ):
            self.assertIn(field, diagnostics)
            self.assertIs(type(diagnostics[field]), int)
            self.assertGreaterEqual(diagnostics[field], 0)

        self.assertIn("carrierSenseConfigured", diagnostics)
        self.assertIs(type(diagnostics["carrierSenseConfigured"]), bool)
        self.assertIn("carrierSenseAtLastDataEdge", diagnostics)
        self.assertIs(type(diagnostics["carrierSenseAtLastDataEdge"]), bool)
        self.assertIn("carrierSenseActive", diagnostics)
        self.assertIs(type(diagnostics["carrierSenseActive"]), bool)
        if not diagnostics["carrierSenseConfigured"]:
            self.assertFalse(diagnostics["carrierSenseActive"])

        last = diagnostics["last"]
        integer_fields = (
            "sequence",
            "timestamp",
            "pulseCount",
            "rssi",
            "code",
            "bitLength",
        )
        for field in integer_fields:
            self.assertIs(type(last[field]), int)
        self.assertIsInstance(last["estimatedTe"], (int, float))
        self.assertIs(type(last["protocol"]), str)
        self.assertIs(type(last["outcome"]), str)
        self.assertTrue(last["outcome"])
        self.assertIs(type(last["preview"]), str)
        preview_tokens = last["preview"].split()
        for previous, current in zip(preview_tokens, preview_tokens[1:]):
            self.assertNotEqual(previous[-1], current[-1])
        if last["outcome"] == "accepted":
            self.assertTrue(last["protocol"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
