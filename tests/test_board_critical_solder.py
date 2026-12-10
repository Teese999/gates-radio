#!/usr/bin/env python3
"""Регрессия: обязательную промежуточную пайку D12 нельзя потерять на схеме."""

import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SHEETS = ROOT / "hardware" / "legacy-main" / "board" / "assembly-sheets.html"


class CriticalSolderRenderingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run(
            [sys.executable, str(SHEETS.with_name("gen_sheets.py"))],
            cwd=ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        cls.html = SHEETS.read_text(encoding="utf-8")

    def test_d12_has_prominent_mandatory_solder_callout(self):
        marker = "D12 — ОБЯЗАТЕЛЬНО ПРИПАЯТЬ +12 В"
        self.assertGreaterEqual(
            self.html.count(marker),
            2,
            "Надпись должна быть и над схемой, и непосредственно на SVG-чертёже",
        )

    def test_d12_break_has_dedicated_continuity_check(self):
        self.assertIn("D11 ↔ J11", self.html)
        self.assertIn("0–2 Ом, должен пищать", self.html)


if __name__ == "__main__":
    unittest.main()
