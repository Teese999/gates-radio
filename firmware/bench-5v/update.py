#!/usr/bin/env python3
"""Локальное OTA для SmartGate-5V. Только образ приложения, без сборки и внешних зависимостей."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import sys
import time

DIRECTORY = Path(__file__).resolve().parent
HOST = "192.168.4.1"
VERSION = "v1.2.0-F"
PERF80_VERSION = "v1.2.0-P80"
SLOT_SIZE = 0x180000


def image(perf80=False):
    name = "perf80.bin" if perf80 else "firmware.bin"
    version = PERF80_VERSION if perf80 else VERSION
    data = (DIRECTORY / name).read_bytes()
    checksums = (DIRECTORY / "SHA256SUMS").read_text(encoding="ascii").splitlines()
    expected = [line.split()[0] for line in checksums if line.split()[1:] == [name]]
    if expected != [hashlib.sha256(data).hexdigest()]:
        raise ValueError(f"Контрольная сумма {name} не совпадает. Запись отменена.")
    if not data.startswith(b"\xe9") or len(data) > SLOT_SIZE or version.encode() not in data:
        raise ValueError("Неверная версия или размер образа ESP32.")
    return data


def api(path, body=None, headers=None):
    con = http.client.HTTPConnection(HOST, timeout=100 if body else 3)
    try:
        con.request("POST" if body else "GET", "/api/" + path, body, headers or {})
        response = con.getresponse()
        if response.status != 200:
            raise ValueError(f"{path} вернул HTTP {response.status}. Проверьте панель.")
        obj = json.loads(response.read())
        if not isinstance(obj, dict):
            raise ValueError("Неожиданный ответ устройства.")
        return obj
    finally:
        con.close()


def info():
    data = api("system/info")
    if data.get("board") != "gate-5v" or not isinstance(data.get("keyCount"), int):
        raise ValueError("По этому адресу нет контроллера gate-5v. Запись отменена.")
    return data


def verify(after, count, version, *, migrated=False):
    if after.get("firmware") != version:
        raise ValueError("Новая версия не подтверждена.")
    if after["keyCount"] != count:
        raise ValueError("Количество ключей изменилось. Оставьте привод отключённым.")
    gate, config = api("gate/status"), api("gate/config")
    if gate.get("phase") != "stopped" or not gate.get("ready") or not after.get("cc1101Initialized"):
        raise ValueError("Проверьте состояние выходов и CC1101 до подключения привода.")
    up, down = config.get("openDuration"), config.get("closeDuration")
    print(f"Версия {version}. Ключей {count}. CC1101 готов. Движение выключено.")
    print(f"Открытие {up} с, закрытие {down} с.")
    if not all(type(v) is int and 1 <= v <= 60 for v in (up, down)):
        raise ValueError("Некорректные лимиты выходов. Проверьте их в настройках панели.")
    if migrated and (up, down) != (10, 10):
        raise ValueError("После обновления ожидалось по 10 с. Проверьте лимиты в настройках панели.")


def update(data, perf80=False):
    version = PERF80_VERSION if perf80 else VERSION
    before = info()
    count = before["keyCount"]
    if before.get("firmware") == version:
        print("Эта версия уже установлена. Повторной записи не будет.")
        return verify(before, count, version)
    compatible = ("v1.0", "v1.1.0-F")
    if perf80:
        compatible += ("v1.1.0-P80", VERSION)
    if before.get("firmware") not in compatible or "bootId" not in before:
        raise ValueError("Несовместимая версия. Сверьте распайку и выбор прошивки F или P80.")
    if api("keys/status").get("learningMode") is not False:
        raise ValueError("Остановите обучение пультов и повторите команду.")
    if api("gate/status").get("phase") != "stopped":
        raise ValueError("Движение активно. Запись отменена.")
    print(f"Контроллер gate-5v, ключей {count}. Записываю приложение. Не отключайте питание.", flush=True)
    boundary = "----SmartGateFirmware" + hashlib.sha256(data).hexdigest()[:20]
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="update"; filename="firmware.bin"\r\n'
            'Content-Type: application/octet-stream\r\n\r\n').encode()
    body += data + f"\r\n--{boundary}--\r\n".encode()
    try:
        response = api("ota/firmware", body, {"Content-Type": "multipart/form-data; boundary=" + boundary})
        if response.get("success") is not True:
            raise ValueError("ESP32 отклонила прошивку. Проверьте панель.")
    except (OSError, http.client.HTTPException, json.JSONDecodeError):
        # Если при перезагрузке потеряли ответ, проверяем версию. Не повторяем POST.
        print("Ответ на загрузку потерян. Проверяю, запустилась ли новая версия.")
    print("Ожидаю перезапуска. Если Wi-Fi отключился, снова выберите SmartGate-5V.", flush=True)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        time.sleep(2)
        try:
            after = info()
            if after.get("bootId") not in (None, before["bootId"]):
                return verify(after, count, version, migrated=before["firmware"] != VERSION)
        except (OSError, http.client.HTTPException, json.JSONDecodeError):
            continue
    raise ValueError("Перезапуск не подтверждён. Подключитесь к SmartGate-5V и проверьте версию в панели.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="проверить файл без подключения к плате")
    parser.add_argument("--perf80", action="store_true", help="плата P80 с R18–R20 на J3, I3, H3 и подъёмом на GPIO2")
    args = parser.parse_args()
    data = image(args.perf80)
    version = PERF80_VERSION if args.perf80 else VERSION
    print(f"Образ {version} проверен, {len(data)} байт.")
    if not args.check:
        update(data, args.perf80)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, http.client.HTTPException) as exc:
        sys.exit(f"Проверка не пройдена. {exc}\nСеть SmartGate-5V, панель http://{HOST}/")
