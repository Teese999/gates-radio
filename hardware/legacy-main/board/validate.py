#!/usr/bin/env python3
"""Проверка board.json: геометрия, пины, цепи, шаги сборки.

Запуск: python3 hardware/board/validate.py
Гоняем после каждой правки раскладки — дешевле, чем найти наложение с паяльником в руках.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

CC1101_PINOUT = {
    "GND": ([46, 6], "GND_RF"),
    "VCC": ([47, 6], "P3V3"),
    "GDO0": ([46, 7], "CC_GDO0"),
    "CSN": ([47, 7], "CC_CSN"),
    "SCK": ([46, 8], "SPI_SCK"),
    "MOSI": ([47, 8], "SPI_MOSI"),
    "MISO": ([46, 9], "SPI_MISO"),
    "GDO2": ([47, 9], "CC_GDO2"),
}


def main() -> int:
    with open(os.path.join(HERE, "board.json"), encoding="utf-8") as f:
        d = json.load(f)

    cols, rows = d["board"]["cols"], d["board"]["rows"]
    errs = []

    def inside(col, row):
        return 1 <= col <= cols and 1 <= row <= rows

    # --- геометрия: тела компонентов в пределах платы и не налезают друг на друга ---
    occupied = {}
    for c in d["components"]:
        x1, y1, x2, y2 = c["body"]
        if not (inside(x1, y1) and inside(x2, y2)):
            errs.append(f"{c['id']}: тело за краем платы {c['body']}")
        # тела могут иметь дробные границы (габарит не кратен шагу 2.54) —
        # занятость считаем по накрытым отверстиям
        from math import ceil, floor
        for col in range(ceil(x1), floor(x2) + 1):
            for row in range(ceil(y1), floor(y2) + 1):
                occupied.setdefault((col, row), []).append(c["id"])

    overlaps = {}
    for ids in occupied.values():
        if len(ids) > 1:
            key = tuple(sorted(set(ids)))
            overlaps[key] = overlaps.get(key, 0) + 1
    for pair, n in overlaps.items():
        errs.append(f"пересечение тел {' и '.join(pair)}: {n} отверстий")

    # --- пины: в пределах платы, по одному на отверстие ---
    holes = {}
    for c in d["components"]:
        for p in c.get("pins", []):
            col, row = p["hole"]
            if not inside(col, row):
                errs.append(f"{c['id']}.{p['name']}: пин за краем платы {p['hole']}")
            holes.setdefault((col, row), []).append(f"{c['id']}.{p['name']}")
    for hole, names in holes.items():
        if len(names) > 1:
            errs.append(f"два пина в одном отверстии {list(hole)}: {', '.join(names)}")

    # --- цоколёвка CC1101: вид сверху, компоненты вверх, SMA вправо ---
    u2 = next((c for c in d["components"] if c["id"] == "U2"), None)
    if u2 is None:
        errs.append("нет компонента U2 (CC1101)")
    else:
        actual = {p["name"]: (p["hole"], p.get("net")) for p in u2.get("pins", [])}
        for name, expected in CC1101_PINOUT.items():
            if actual.get(name) != expected:
                errs.append(
                    f"U2.{name}: ожидалось отверстие {expected[0]}, цепь {expected[1]}; "
                    f"получено {actual.get(name)}"
                )

    # --- цепи: объявлены ровно те, что стоят на пинах ---
    declared = {n["id"] for n in d["nets"]}
    used = {p["net"] for c in d["components"] for p in c.get("pins", []) if "net" in p}
    if used - declared:
        errs.append(f"цепи есть на пинах, но не объявлены: {sorted(used - declared)}")
    if declared - used:
        errs.append(f"цепи объявлены, но ни на одном пине: {sorted(declared - used)}")

    # --- маршруты: в пределах платы, и каждый пин цепи ими задет ---
    # Пин может стоять в середине маршрута — это «ромашка» на одном пятачке, так и паяют.
    pins_of_net = {}
    for c in d["components"]:
        for p in c.get("pins", []):
            if "net" in p and not p.get("internal"):
                pins_of_net.setdefault(p["net"], set()).add(tuple(p["hole"]))

    for net in d["nets"]:
        touched = set()
        for route in net["routes"]:
            taps = {tuple(t) for t in route.get("taps", [])}
            for critical in route.get("criticalTaps", []):
                hole = tuple(critical.get("hole", []))
                if len(hole) != 2 or not inside(*hole):
                    errs.append(f"{net['id']}: критическая пайка имеет неверную точку {list(hole)}")
                    continue
                if hole not in taps:
                    errs.append(
                        f"{net['id']}: критическая пайка {list(hole)} не объявлена в taps"
                    )
                if not critical.get("label"):
                    errs.append(f"{net['id']}: у критической пайки {list(hole)} нет подписи")
                check = critical.get("check")
                if not isinstance(check, dict) or not check.get("label") or not check.get("expected"):
                    errs.append(f"{net['id']}: у критической пайки {list(hole)} нет полной проверки")
                else:
                    for key in ("from", "to"):
                        point = check.get(key, [])
                        if len(point) != 2 or not inside(*point):
                            errs.append(
                                f"{net['id']}: проверка критической пайки {list(hole)} "
                                f"имеет неверную точку {key}={point}"
                            )
            for col, row in route["path"]:
                if not (inside(col, row) or net.get("offBoard")):
                    errs.append(f"{net['id']}: точка маршрута за краем платы {[col, row]}")
                touched.add((col, row))
        missed = pins_of_net.get(net["id"], set()) - touched
        if missed:
            errs.append(
                f"{net['id']}: пины не подключены маршрутом: "
                + ", ".join(str(list(m)) for m in sorted(missed))
            )

    # --- концы маршрутов: паяться некуда, если конец не на выводе детали ---
    # Изолированный провод соединяет только концами: его изгиб в пустом пятачке —
    # НЕ пайка. Значит конец каждого маршрута обязан быть либо выводом детали этой
    # цепи, либо концом другого маршрута той же цепи, либо точкой на «дорожке»
    # (голая проволока пропаяна на каждом пятачке по пути), либо ЯВНО объявленным
    # отводом (route["taps"]) — местом, где провод намеренно пропаян в пятачок.
    def lattice(path):
        """Все узлы сетки на ортогональной ломаной, а не только вершины."""
        pts = set()
        for (x1, y1), (x2, y2) in zip(path, path[1:]):
            if x1 == x2:
                for y in range(min(y1, y2), max(y1, y2) + 1):
                    pts.add((x1, y))
            elif y1 == y2:
                for x in range(min(x1, x2), max(x1, x2) + 1):
                    pts.add((x, y1))
            else:
                pts.add((x1, y1))
                pts.add((x2, y2))
        return pts

    for net in d["nets"]:
        if net.get("offBoard"):
            continue
        pins = pins_of_net.get(net["id"], set())
        ends, solderable = [], set(pins)
        for route in net["routes"]:
            path = [tuple(p) for p in route["path"]]
            ends.append((path[0], route))
            ends.append((path[-1], route))
            solderable.add(path[0])
            solderable.add(path[-1])
            solderable.update(tuple(t) for t in route.get("taps", []))
            if route.get("medium") == "trace":
                solderable.update(lattice(path))
        for pt, route in ends:
            # Вывод ЛЮБОЙ детали — законное место пайки: так лучи звезды садятся
            # на пятачки узла STAR, а отводы шины — на пины понижаек.
            if pt in pins or pt in holes:
                continue
            others = [r for r in net["routes"] if r is not route]
            ok = any(
                pt == tuple(r["path"][0])
                or pt == tuple(r["path"][-1])
                or pt in {tuple(t) for t in r.get("taps", [])}
                or (r.get("medium") == "trace" and pt in lattice([tuple(p) for p in r["path"]]))
                for r in others
            )
            if not ok:
                errs.append(
                    f"{net['id']}: конец маршрута {list(pt)} висит в пустом отверстии — "
                    f"ни вывод детали, ни конец другого маршрута, ни отвод (taps)"
                )

    # --- узлы цепи: если в отверстии сходятся два маршрута одной цепи, то КАЖДЫЙ
    #     проходящий через него маршрут обязан быть там пропаян. Изолированный провод,
    #     который просто делает изгиб в этом пятачке, ветку не питает — цепь рвётся,
    #     а на чертеже выглядит целой.
    for net in d["nets"]:
        if net.get("offBoard"):
            continue
        covers, soldered_at = {}, {}
        for ri, route in enumerate(net["routes"]):
            path = [tuple(p) for p in route["path"]]
            med = route.get("medium", "wire")
            cov = set()
            for a, b in zip(path, path[1:]):
                cov.update(lattice([a, b]))
            for h in cov:
                covers.setdefault(h, set()).add(ri)
            sold = {path[0], path[-1]} | {tuple(t) for t in route.get("taps", [])}
            if med == "trace":
                sold |= cov
            for h in sold:
                soldered_at.setdefault(h, set()).add(ri)
        for h, ris in covers.items():
            if len(ris) < 2:
                continue
            unsoldered = ris - soldered_at.get(h, set())
            if unsoldered:
                names = ", ".join(
                    f"#{ri} ({net['routes'][ri].get('note', '')[:28]})" for ri in sorted(unsoldered)
                )
                errs.append(
                    f"{net['id']}: в узле {list(h)} сходятся {len(ris)} маршрута, "
                    f"но {names} проходит транзитом без пайки — добавь его в taps"
                )

    # --- краевые полосы: запрет только если соседние пятачки электрически
    #     соединены (joined). У фактической платы овалы НЕЗАВИСИМЫ — ряды
    #     с ними используются как обычные, проверка не нужна. ---
    es = d["board"].get("edgeStrips", {})
    joined = es.get("joined", True)
    strip_cols = set(es.get("cols", [])) if joined else set()
    strip_rows = set(es.get("rows", [])) if joined else set()

    def on_strip(col, row):
        return col in strip_cols or row in strip_rows

    if strip_cols or strip_rows:
        for c in d["components"]:
            for p in c.get("pins", []):
                if on_strip(*p["hole"]):
                    errs.append(f"{c['id']}.{p['name']}: пин на краевой полосе {p['hole']}")
        for net in d["nets"]:
            for route in net["routes"]:
                for col, row in route["path"]:
                    if on_strip(col, row):
                        errs.append(f"{net['id']}: точка маршрута на краевой полосе {[col, row]}")

    # --- крепёжные отверстия врезаются в сетку: пятачки рядом не использовать ---
    mh = d["board"].get("mountingHoles")
    if mh and not isinstance(mh, list):
        off = d["board"].get("gridOffsetMM", [0, 0])
        pitch_mm = d["board"]["pitch"]
        keep = (mh.get("diameter", 3.2) / 2) + 1.2   # радиус запрета до центра пятачка, мм
        def near_mount(col, row):
            px, py = off[0] + (col - 1) * pitch_mm, off[1] + (row - 1) * pitch_mm
            return any((px - x) ** 2 + (py - y) ** 2 < keep ** 2 for x, y in mh.get("positions", []))
        for c in d["components"]:
            for p in c.get("pins", []):
                if near_mount(*p["hole"]):
                    errs.append(f"{c['id']}.{p['name']}: пин под крепёжным отверстием {p['hole']}")
        for net in d["nets"]:
            for route in net["routes"]:
                for col, row in route["path"]:
                    if near_mount(col, row):
                        errs.append(f"{net['id']}: точка маршрута под крепёжным отверстием {[col, row]}")

    # --- нижний ярус (powerBoards): геометрия каждой платы и уникальность id ---
    comp_ids = {c["id"] for c in d["components"]}
    pb_ids = set()
    for pboard in d.get("powerBoards", {}).get("boards", []):
        pcols, prows = pboard["board"]["cols"], pboard["board"]["rows"]
        for c in pboard["components"]:
            pb_ids.add(c["id"])
            x1, y1, x2, y2 = c["body"]
            if not (1 <= x1 <= pcols and 1 <= x2 <= pcols and 1 <= y1 <= prows and 1 <= y2 <= prows):
                errs.append(f"{pboard['id']} {c['id']}: тело за краем платы {c['body']}")
            for p in c.get("pins", []):
                col, row = p["hole"]
                if not (1 <= col <= pcols and 1 <= row <= prows):
                    errs.append(f"{pboard['id']} {c['id']}.{p['name']}: пин за краем {p['hole']}")
    if pb_ids & comp_ids:
        errs.append(f"id повторяются между ярусами: {pb_ids & comp_ids}")

    # --- узлы в корпусе: связи ведут к существующим компонентам или узлам ---
    enc = d.get("enclosure", {})
    enc_ids = {n["id"] for n in enc.get("nodes", [])}
    for link in enc.get("links", []):
        for end in ("from", "to"):
            if link[end] not in comp_ids | enc_ids | pb_ids:
                errs.append(f"связь в корпусе ведёт в никуда: {link[end]}")

    # --- шаги сборки ссылаются на существующие объекты ---
    zone_ids = {z["id"] for z in d["zones"]}
    for s in d["steps"]:
        hl = s.get("highlight", {})
        for x in hl.get("components", []):
            if x not in comp_ids:
                errs.append(f"шаг {s['n']}: нет компонента {x}")
        for x in hl.get("nets", []):
            if x not in declared:
                errs.append(f"шаг {s['n']}: нет цепи {x}")
        for x in hl.get("zones", []):
            if x not in zone_ids:
                errs.append(f"шаг {s['n']}: нет зоны {x}")

    pitch = d["board"]["pitch"]
    print(
        f"плата {cols}x{rows} отверстий = {(cols - 1) * pitch:.0f}x{(rows - 1) * pitch:.0f} мм | "
        f"компонентов {len(d['components'])}, цепей {len(d['nets'])}, шагов {len(d['steps'])}"
    )

    def center(cid):
        x1, y1, x2, y2 = next(c for c in d["components"] if c["id"] == cid)["body"]
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def dist_mm(a, b):
        return (((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5) * pitch

    print("разнос узлов:")
    for label, a, b in [
        ("CC1101 ↔ SIM800L", "U2", "U3"),
        ("CC1101 ↔ понижайка 5 В", "U2", "U5"),
        ("CC1101 ↔ реле K1", "U2", "K1"),
        ("понижайка 4 В ↔ SIM800L", "U4", "U3"),
    ]:
        print(f"  {label}: {dist_mm(center(a), center(b)):.0f} мм")

    if errs:
        print("\nПРОБЛЕМЫ:")
        for e in errs:
            print("  •", e)
        return 1

    print("\nOK: наложений нет, цепи сходятся, шаги ссылаются на существующее")
    return 0


if __name__ == "__main__":
    sys.exit(main())
