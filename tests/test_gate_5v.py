"""Проверка соединений стенда 5 В и алгоритма, который собирается в ESP32."""
import csv
import itertools
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / "hardware"


class Controller5V(unittest.TestCase):
    def test_motion(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "motion"
            subprocess.run(["c++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-Iinclude", "tests/cpp/test_gate_motion.cpp", "-o", str(binary)],
                           cwd=ROOT, check=True)
            subprocess.run([binary], check=True)

    @classmethod
    def setUpClass(cls):
        with (HW / "wiring.csv").open() as f:
            cls.nets = {(r["ref"], r["pin"]): r["net"] for r in csv.DictReader(f)}

    def test_contacts(self):
        # Имена сетей из электрической схемы, выводы групп по даташиту G5V-2.
        for up, down, light in itertools.product([False, True], repeat=3):
            with self.subTest(up=up, down=down, light=light):
                graph = {}
                def join(a, b):
                    if a is not None and b is not None:
                        graph.setdefault(a, set()).add(b)
                        graph.setdefault(b, set()).add(a)
                for k, on in [("K1", up), ("K2", down)]:
                    for common, nc, no in [("4", "6", "8"), ("13", "11", "9")]:
                        join(self.nets[k, common], self.nets.get((k, no if on else nc)))
                if light:
                    join(self.nets["Q3", "2"], self.nets["Q3", "3"])
                gnd = self.nets["J1", "2"]
                live = {gnd}
                stack = [gnd]
                while stack:
                    for net in graph.get(stack.pop(), set()) - live:
                        live.add(net)
                        stack.append(net)
                self.assertEqual([self.nets["J2", str(i)] in live for i in [1, 2, 3]],
                                 [up and not down, down and not up, light])
                self.assertNotIn("+5V", live)
                self.assertNotIn("+3V3", live)
        self.assertEqual({net for (ref, _), net in self.nets.items() if ref == "J2"},
                         {"UP", "DOWN", "LIGHT"})

    def test_gpio_and_drivers(self):
        header = (ROOT / "include" / "BoardPins.h").read_text()
        pins = dict(re.findall(r"constexpr int (\w+) = (\d+);", header))
        with (HW / "wiring.csv").open() as f:
            gpios = {r["net"]: r["function"][2:] for r in csv.DictReader(f)
                     if r["ref"] == "U1" and r["function"].startswith("IO")}
        for name, net in {"Up": "UP_EN", "Down": "DOWN_EN", "Light": "LIGHT_EN",
                          "FeedbackA": "FB_A", "FeedbackB": "FB_B", "RadioCS": "RF_CSN",
                          "RadioGDO0": "RF_GDO0", "RadioGDO2": "RF_GDO2", "RadioSCK": "RF_SCK",
                          "RadioMISO": "RF_MISO", "RadioMOSI": "RF_MOSI"}.items():
            self.assertEqual(gpios[net], pins[name])
        self.assertEqual(len(set(pins.values())), len(pins))
        for i, label in enumerate(["UP", "DOWN", "LIGHT"], 1):
            q = f"Q{i}"
            self.assertEqual(self.nets[q, "2"], "GND")
            self.assertEqual(self.nets[f"R{i}", "1"], label + "_EN")
            self.assertEqual(self.nets[f"R{i}", "2"], self.nets[q, "1"])
            self.assertEqual(self.nets[f"R{i+3}", "1"], self.nets[q, "1"])
            self.assertEqual(self.nets[f"R{i+3}", "2"], "GND")
            if i < 3:
                self.assertEqual(self.nets[q, "3"], self.nets[f"K{i}", "16"])
                self.assertEqual(self.nets[f"D{i}", "2"], self.nets[q, "3"])
                self.assertEqual(self.nets[f"D{i}", "1"], "+5V")
                self.assertEqual(self.nets[f"K{i}", "1"], "+5V")
        self.assertEqual(self.nets["U2", "VCC"], "+3V3")
        self.assertEqual(self.nets["U2", "GND"], "GND")

    def test_30pin_symbol_connects_labels_at_real_pin_endpoints(self):
        # Независимая проверка координат в сохранённой схеме (символ двухсторонний).
        source=(HW/'gate-5v.kicad_sch').read_text()
        pins=source.split('(symbol "U1_1_1"',1)[1].split('(symbol "Gate5V:U2"',1)[0]
        at=re.search(r'\(symbol \(lib_id "Gate5V:U1"\) \(at ([\d.]+) ([\d.]+) 0\)',source)
        cx,cy=map(float,at.groups());found=set()
        for dx,dy,angle,num in re.findall(r'\(pin passive line \(at ([-\d.]+) ([-\d.]+) (0|180)\).*?\(number "([AB]\d+)"',pins):
            found.add(num);left=num[0]=='A';x,y=cx+float(dx),cy-float(dy)
            self.assertEqual(int(angle),0 if left else 180);self.assertEqual(float(dx)<0,left)
            net=self.nets.get(('U1',num));entry=f'(at {x:.2f} {y:.2f}'
            if net:self.assertIn(f'(label "{net}" {entry} {180 if left else 0})',source)
            else:self.assertIn(f'(no_connect {entry})',source)
        self.assertEqual(found,{f'{r}{i}' for r in 'AB' for i in range(1,16)})

    def test_exports_match_source(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("gate_schematic", HW / "export_schematic.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp)
            module.generate(target)
            for name in ("gate-5v.kicad_sch", "wiring.csv"):
                self.assertEqual((HW / name).read_bytes(), (target / name).read_bytes())
