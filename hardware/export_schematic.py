"""Схема соединений и таблица цепей платы 5 В. Запуск из любой директории."""
import csv
import json
import sys
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import esp32_devkit30 as devkit

PROJECT = "gate-5v"
# Номер вывода, обозначение на символе, имя электрической цепи.
# Координаты центров заданы на сетке 1,27 мм. Без посадочных мест.
parts = {}


def part(ref, value, x, y, pins):
    parts[ref] = (value, x, y, pins)


part("J1", "Питание 5 В", 26, 23, [("1", "+5V", "+5V"), ("2", "0V", "GND")])
part("U1", devkit.NAME, 34, 72, devkit.PINS)
part("U2", "CC1101 3V3", 26, 136, [
    (name, name, net) for name, net in [
        ("VCC", "+3V3"), ("GND", "GND"), ("CSN", "RF_CSN"), ("GDO0", "RF_GDO0"),
        ("GDO2", "RF_GDO2"), ("SCK", "RF_SCK"), ("MISO", "RF_MISO"), ("MOSI", "RF_MOSI")]])
part("J3", "Резерв датчика", 26, 177, [
    ("1", "GND", "GND"), ("2", "FB_A", "FB_A"), ("3", "FB_B", "FB_B")])
part("J2", "Команды привода", 236, 23, [
    ("1", "UP", "UP"), ("2", "DOWN", "DOWN"), ("3", "LIGHT", "LIGHT")])

# COM_A получает общий минус через НЗ контакт второго реле.
# Если обе катушки включены, у обоих выходов разомкнут путь к минусу.
for i, (direction, other, x) in enumerate([("UP", "DOWN", 98), ("DOWN", "UP", 167)], 1):
    part(f"K{i}", "G5V-2-H1 DC5", x, 38, [
        ("1", "COIL+", "+5V"), ("16", "COIL−", f"COIL_{direction}"),
        ("4", "COM_A", f"ALLOW_{direction}"), ("6", "NC_A", None), ("8", "NO_A", direction),
        ("13", "COM_B", "GND"), ("11", "NC_B", f"ALLOW_{other}"), ("9", "NO_B", None)])
    part(f"D{i}", "1N4007", x, 70, [("1", "K", "+5V"), ("2", "A", f"COIL_{direction}")])
for i, (direction, drain, x) in enumerate([
    ("UP", "COIL_UP", 98), ("DOWN", "COIL_DOWN", 167), ("LIGHT", "LIGHT", 236)
], 1):
    gate = f"G_{direction}"
    part(f"Q{i}", "AO3400A", x, 97, [("1", "G", gate), ("2", "S", "GND"), ("3", "D", drain)])
    part(f"R{i}", "330 Ω", x, 121, [("1", "1", f"{direction}_EN"), ("2", "2", gate)])
    part(f"R{i+3}", "47 kΩ", x, 144, [("1", "1", gate), ("2", "2", "GND")])
for i, (value, net, x, y) in enumerate([
    ("100 µF / 10 V", "+5V", 98, 175), ("100 nF", "+5V", 167, 175),
    ("100 nF", "+3V3", 98, 198), ("10 µF", "+3V3", 167, 198)
], 1):
    part(f"C{i}", value, x, y, [("1", "+" if i == 1 else "1", net), ("2", "−" if i == 1 else "2", "GND")])
for ref, net, y in [("R7", "FB_A", 175), ("R8", "FB_B", 198)]:
    part(ref, "10 kΩ · DNP", 236, y, [("1", "1", "+3V3"), ("2", "2", net)])


def uid(name):
    return str(uuid5(NAMESPACE_URL, f"gates-radio/{PROJECT}/{name}"))


def q(s):
    return json.dumps(s, ensure_ascii=False)


def mm(grid):
    return f"{grid * 1.27:.2f}"


def xy(x, y):
    return f"{mm(x)} {mm(y)}"


def generate(destination=HERE):
    root = uid("sheet")
    libs, body = [], []
    font = '(effects (font (size 1.27 1.27)))'
    stroke = '(stroke (width 0.254) (type default))'
    for ref, (value, x, y, pins) in parts.items():
        h = 16 if ref == "U1" else len(pins) + 1
        lib = f"Gate5V:{ref}"
        ref_prefix = ref.rstrip("0123456789")
        outline = f'(rectangle (start {xy(-10,h)}) (end {xy(10,-h)}) {stroke} (fill (type background)))'
        libpins, instancepins = [], []
        for j, (number, name, net) in enumerate(pins):
            if ref == "U1":
                # USB внизу символа, контакт 1 каждого ряда внизу. Слева A, справа B.
                dx = -14 if number.startswith("A") else 14
                dy = 2*(int(number[1:])-8)
            else:
                dx, dy = 14, len(pins)-1-2*j
            angle = 0 if dx < 0 else 180
            libpins.append(f'(pin passive line (at {xy(dx,dy)} {angle}) (length 5.08) (name {q(name)} {font}) (number {q(number)} {font}))')
            instancepins.append(f'(pin {q(number)} (uuid "{uid(ref+number)}"))')
            pos = xy(x+dx, y-dy)
            if net is None:
                body.append(f'(no_connect (at {pos}) (uuid "{uid(ref+number+"/nc")}"))')
            else:
                la, justify = (180, "right") if dx < 0 else (0, "left")
                body.append(f'(label {q(net)} (at {pos} {la}) (effects (font (size 1.27 1.27)) (justify {justify} bottom)) (uuid "{uid(ref+number+"/label")}"))')
        libs.append(f'''(symbol "{lib}" (pin_names (offset 0.762)) (in_bom yes) (on_board yes)
  (property "Reference" "{ref_prefix}" (at 0 {mm(h+2)} 0) {font})
  (property "Value" {q(value)} (at 0 {mm(-h-2)} 0) {font})
  (symbol "{ref}_0_1" {outline})
  (symbol "{ref}_1_1" {' '.join(libpins)}))''')
        dnp = " (dnp yes)" if ref in {"R7", "R8"} else ""
        body.append(f'''(symbol (lib_id "{lib}") (at {xy(x,y)} 0) (unit 1) (in_bom yes) (on_board yes){dnp}
  (uuid "{uid(ref)}")
  (property "Reference" "{ref}" (at {xy(x,y-h-2)} 0) {font})
  (property "Value" {q(value)} (at {xy(x,y+h+2)} 0) {font})
  {' '.join(instancepins)}
  (instances (project "{PROJECT}" (path "/{root}" (reference "{ref}") (unit 1)))))''')
    for x, label in [(26, "Питание, ESP32, радио"), (98, "K1 · вверх"), (167, "K2 · вниз"), (236, "Клеммы и свет")]:
        body.append(f'(text {q(label)} (at {xy(x,9)} 0) (effects (font (size 2 2))) (uuid "{uid(label)}"))')
    (destination / f"{PROJECT}.kicad_sch").write_text(
        f'''(kicad_sch (version 20230121) (generator eeschema)
  (uuid "{root}") (paper "A3")
  (title_block (title "Контроллер ворот · 5 В") (rev "B-30P") (comment 1 "Схема соединений. J2 замыкается на GND. Площадка датчика пока свободна."))
  (lib_symbols\n''' + "\n".join(libs) + ")\n" + "\n".join(body)
        + '\n  (sheet_instances (path "/" (page "1")))\n)\n', encoding="utf-8")
    with (destination / "wiring.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["net", "ref", "pin", "function", "part"])
        writer.writerows(sorted((net, ref, number, name, value) for ref, (value, _, _, pins)
                                in parts.items() for number, name, net in pins if net is not None))


if __name__ == "__main__":
    generate()
