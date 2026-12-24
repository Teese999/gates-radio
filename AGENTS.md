# AGENTS.md

Документация проекта для будущих сессий. Описывает реальное состояние кода.

## ⚠️ Перед началом работы (обязательно)

**1. Сначала — граф знаний, потом код.** Прежде чем отвечать на вопросы об архитектуре или искать по файлам:
- Открой `graphify-out/wiki/index.md` — это точка входа в граф знаний проекта (сущности, связи, сообщества).
- Для навигации/обзоров используй `graphify-out/obsidian/_COMMUNITY_*.md`, для сырых связей — `graphify-out/graph.json`.
- Сырые исходники читай только когда граф не дал ответа или нужны точные строки.
- Запросы к графу: `/graphify query "вопрос"`, путь между узлами: `/graphify path "A" "B"`, объяснение узла: `/graphify explain "X"`.

**2. После изменений кода — обнови граф:** `/graphify . --update --obsidian` (инкрементально). Сборочные артефакты (`data/static/`, минифицированный `main.*.js`) в граф не включаем — это шум. `graphify-out/` в `.gitignore`, строится локально.

**3. Самообучение на ошибках.** В начале сессии прочитай `tasks/lessons.md`. После КАЖДОЙ правки/замечания от пользователя или найденного бага — допиши туда урок: что пошло не так, почему, и правило, которое не даст повторить ошибку. Не повторяй ошибки, уже записанные там.

## Ветка нового привода 5 В

**Плата 60 × 80 мм P80** использует отдельное окружение `pio run -e perf80`, образ `firmware/bench-5v/perf80.bin` и обновление `python3 firmware/bench-5v/update.py --perf80`. Модель и монтаж в `hardware/board/perfboard.py`, цепи `hardware/wiring-perf80.csv`, схема `hardware/gate-5v-perf80.kicad_sch`. Для этого варианта действует `PERF80_PINS` из `hardware/esp32_devkit30.py`. Вверх H15 → F13 GPIO2, вниз K15 → G13 GPIO4, свет N15 → F3 GPIO12. CC1101 R18 CSN → J3 GPIO25, R19 MOSI → I3 GPIO26, R20 GDO2 → H3 GPIO27. R17 оставлен на 3,3 В. GND на ESP32 только через D13. На J5 контакты 1–5 идут +5 В, GND, UP, DOWN, LIGHT. У прежней платы 60 × 80 с CSN в M13 остаётся прошивка F. Перед подключением привода проверять физическое направление каждого выхода.

### Предыдущие платы F и F3 · окружение esp32dev

Макетка F3 без реле работает с прошивкой F. В `hardware/board/layout.py` заданы общие координаты F3_POSES для 60 × 60 мм (direct, 23 × 23) и 60 × 70 мм (inset, 23 × 27). SMA смотрит к краю с клеммами. Дополнительные ряды идут после 23-го. На ней два конденсатора. C1 (100 мкФ) стоит у J1, C3 (100 нФ) у CC1101. Оба провода питания радио идут прямо от U1.B1 и U1.B2. В архивных релейных вариантах оставлены четыре конденсатора. Для монтажа используйте [отдельный лист](hardware/board/assembly.html), [PDF](hardware/board/assembly.pdf), `hardware/gate-5v-direct.kicad_sch` и `hardware/wiring-direct.csv`. Все три BC337-40 выводные, 1=C, 2=B, 3=E. Базы Q1–Q3 подключены к GPIO через 330 Ом. Подтяжки к GND внутренние. R4–R6 удалены. Для GPIO2 и GPIO12 проверяйте загрузку и сброс с отключёнными проводами привода. На макетке блокировка только в прошивке. По информации владельца, в моторе есть защита при двух командах одновременно. GateMotion отклоняет встречную команду и выдерживает 500 мс после остановки. Если GPIO4 и GPIO2 одновременно высокие, оба выхода замкнутся на GND. Схемы и рисунки пересобирает `python3 hardware/export_schematic.py`.

[3D-модель](hardware/board/index.html), монтажный HTML и CSV собирает `python3 hardware/board/build_viewer.py`. Для сборки достаточно соединений 01–27, резерв 28–34 оставлен на листе 09. В 3D резерв отключён по умолчанию. F2 на 100 × 70 мм и четыре старые раскладки на реле сохранены [для сравнения](hardware/board/comparison.md). Пересборка печатного PDF описана в [руководстве](hardware/board/README.md).

Для двух [беспаечных макеток](hardware/board/breadboard.html) берите [PDF без пайки](hardware/board/breadboard.pdf) и `hardware/board/breadboard.csv`. Старую геометрию задаёт `hardware/legacy-main/breadboard-dump.md`, новые контакты и проверку узлов — `hardware/board/breadboard.py`. У ESP32 верхняя гребёнка b22–b36 верхней макетки, нижняя h22–h36 нижней. Средние шины не подключены. CC1101 на восьми проводах. На беспаечном стенде C1 синий 1000 мкФ 25 В, плюс В·f14, минус В·f16, вход J1 в В·h14 и В·h16. Для модели приняты Ø12,5 × 20 мм. C3 104 в Н·h40 (GND) и Н·h42 (3,3 В). Обе пары ножек через одно отверстие. Перед запуском проверить допустимую ёмкость на выходе источника. У платы под пайку другие координаты и прежний C1 100 мкФ.

U1 в этой ветке — ESP32 DevKit V1 CP2102 USB-C, 2×15. При USB слева A1 = VIN, B1 = 3V3, оба вторых контакта — GND. Распиновка выведена из `hardware/esp32_devkit30.py`. Между рядами модели принято 25,4 мм, экземпляр не измерен.

Актуальная схема и назначение клемм в [hardware/connections.md](hardware/connections.md). Источник пинов прошивки в `include/BoardPins.h`. Питание +5 В и GND поступает с внешней платы, CC1101 получает 3,3 В от DevKit. Q1 и Q2 замыкают UP и DOWN на общий минус. Токи трёх входов внешней платы пока неизвестны. Q3 отдельно замыкает LIGHT на минус на 60 с от начала каждого движения.

| Функция | GPIO |
|---|---|
| Q1 вверх / Q2 вниз / Q3 свет | 4 / 2 / 12 |
| Резерв FB_A / FB_B, без опроса | 32 / 33 |
| CC1101 CSN / GDO0 / GDO2 | 21 / 19 / 23 |
| CC1101 SCK / MISO / MOSI | 18 / 5 / 22 |

Старая плата и корпус лежат в `hardware/legacy-main/`. В этой ревизии нет сетевой части, SIM-модуля и автозакрытия. Без датчика состояние концевых положений неизвестно. Веб-панель показывает команды и состояние света.

## Сборка, заливка, логи

PlatformIO, env `esp32dev`, Arduino framework. Зависимости (`platformio.ini`): RadioLib 6.6, ArduinoJson 7, WebSockets. Кастомная таблица разделов — `partitions.csv`.

```bash
platformio run                      # сборка прошивки
platformio run --target upload      # залить прошивку
platformio run --target uploadfs    # залить SPIFFS (фронтенд из smart-gate-frontend/build/)
platformio device monitor --baud 115200
./upload.sh                         # всё сразу: build React → upload → uploadfs
```

### Хранение данных — раздел `userdata` (важно)
Таблица разделов (`partitions.csv`) выделяет отдельный NVS-раздел **`userdata` (256KB @ 0x3B0000)** под ключи и настройки. `main.cpp` пишет туда напрямую через `nvs_*_from_partition("userdata", ...)` (функции `saveSystemState`/`loadSystemState`). Раздел **не затрагивается** ни при `upload`, ни при `uploadfs` — данные пользователя переживают любую перепрошивку. Системный `nvs` (0x9000) — отдельно. Полное стирание всего: `platformio run --target erase`.

## Архитектура

```
src/
  main.cpp              # веб-сервер (:80) + WebSocket (:81) + бизнес-логика + userdata NVS
  CC1101Manager.cpp/.h  # ядро RF: RAW OOK приём, захват импульсов, прогон через мультидекодер
  SubGhzProtocols.cpp/.h# legacy config-массив ALL_PROTOCOLS[] (17 шт), большинство — алиасы
  GateControl.cpp/.h    # таймер ESP-IDF и выходы GPIO4/2/12
  ../include/GateMotion.h # команды привода, ограничение времени и свет
  WiFiManager.cpp/.h    # Wi-Fi
  infrastructure/Logger # логи в Serial + WebSocket
include/
  SubGhzDecoderBase.h   # базовый класс декодера (state machine) + SubGhzMultiDecoderT
  SubGhzDecoder.h       # SubGhzMultiDecoder: 40 декодеров + ProtoGenericOOK fallback
  protocols/Proto*.h    # сами декодеры (CAME, NiceFlo, Keeloq, Princeton, NeroRadio,
                        #   GateTx, StarLine, Batch2, Batch3) — порт Flipper Unleashed
smart-gate-frontend/build/  # готовые файлы SPIFFS, создаются npm run build
smart-gate-frontend/    # исходники React/TS (страницы: Keys, WiFi, Settings)
partitions.csv          # таблица разделов с userdata
reference_*.c           # референс из Flipper (справка, не компилируется)
```

`main.cpp` — монолит (~1670 строк): HTTP-эндпоинты, режим обучения, сравнение/верификация ключей, сериализация состояния в `userdata`.

## Декодирование (главное изменение)

Используется **новый мультидекодер в стиле Flipper Zero**, а НЕ старый перебор конфигов:

1. **`CC1101Manager::onInterrupt()`** (IRAM, фронт на GDO0) — пишет длительности импульсов в `rawSignalTimings[]`/`rawSignalLevels[]`; склейка шума < 40 мкс; конец пакета по большому gap.
2. **`checkReceived()`** (в `loop()`): валидация сигнала, фильтр RSSI (< −100 dBm — шум), затем **прогон буфера импульс-за-импульсом через `SubGhzMultiDecoder::feed()`** (CC1101Manager.cpp ~строка 877). Каждый из ~40 декодеров — свой state machine со своей преамбулой; **первый полностью распознавший пакет побеждает** (`break`). Fallback — `ProtoGenericOOK` (любой OOK 2:1…6:1, ≥20 бит). Если ничего — `RAW/Unknown` (код = хеш).
3. Дальше — фильтры качества кода (нули/единицы/повторяющиеся паттерны) и дедупликация по хешу/коду.
4. **`main.cpp::loop()`**: в `learningMode` сигналы `RAW/Unknown`/`RAW/Custom` **отбрасываются как шум** (сохраняются только декодированные протоколы); иначе `isKeyMatch()` ищет совпадение и `verifyKeySignal()` требует N повторов → `GateControl::command`.

**Список декодеров** — в конструкторе `SubGhzMultiDecoder` (`include/SubGhzDecoder.h`): CAME/Twee/Atomo, Nice FLO/FloR-S, Nero Radio/Sketch, Keeloq, GateTX, Holtek, Linear, Chamberlain, Hormann, FAAC SLH, StarLine, Somfy Telis/Keytis, BFT Mitto, Dooya, Marantec, Clemsa, Doitrand, Phoenix V2, Magellan, Legrand, KingGates, Ansonic, SMC5326, Honeywell(+WDB), Alutech AT-4N, Holtek HT12X, Linear Delta3, Security+ v2, Megacode, iDo, Mastercode, PowerSmart + GenericOOK.

> Старые `SubGhzProtocols.cpp` (`ALL_PROTOCOLS[]`, дедуп до 17 конфигов) и `tryDecodeKnownProtocols()`/`decodeWithProtocols()` в CC1101Manager — **legacy**, в основном пути приёма не используются. Не путать с активным мультидекодером.

## Сравнение ключей (main.cpp)

- `isKeyMatch()`: строгое совпадение протокола + частоты (±1 МГц); ≤32 бит — точное совпадение `bitString`, >32 бит — 95% похожести; fallback по `code` + TE.
- `verifyKeySignal()`: число требуемых повторов зависит от качества декода/RSSI/длины протокола (1–5). В обучении принимает сразу.
- Дедуп для UI: `isDuplicateForDisplay()` + `detectionHistory`.

Структуры: `ReceivedKey` (CC1101Manager.h), `SubGhzDecoderResult` (SubGhzDecoderBase.h), `KeyEntry`/`SystemState` (main.cpp).

## Конфигурация радио (`CC1101Manager::init()`)

ASK/OOK, полный профиль **Momentum AM270**: **битрейт 3.79372 kbps**, **RX BW 270.83 кГц**, частота по умолчанию 433.92 МГц (меняется рантайм через `/api/frequency/set`, 300–928 МГц). Direct/RAW режим: GDO0 = данные, GDO2 = Carrier Sense только для пассивной диагностики (приём им не гейтится). Профиль выбран живым A/B: реальный CAME `0xFD852B` сработал рядом и на требуемой дальней точке; крайние AM650 и 58 кГц дальний HIL не прошли.

## Веб-API (HTTP :80, WebSocket :81)

`GET/POST /api/keys`, `/api/keys/learn|stop|status|delete|update`, `/api/wifi/scan|connect`, `/api/frequency[/set]`, `/api/cc1101/config`, `/api/gate/trigger`, `GET/POST /api/gate/config` (лимиты удержания выходов, с). WebSocket-события: `log`, `key_received`, `key_added`, `wifi_status`. Статика — из SPIFFS. Wi-Fi: всегда AP `SmartGate-5V` / `12345678` (`192.168.4.1`) + mDNS `smartgate-5v.local`; при сохранённых креды — коннект к роутеру.

## Известные ограничения / TODO

- **Rolling code частично:** есть декодеры Keeloq / Security+ v2, но сравнение ключей статическое — настоящий динамический код по-прежнему не валидируется криптографически.
- **FSK/MSK/GFSK** — реально работает только OOK/ASK; часть 868-МГц брелоков не возьмётся.
- **Только приём (RX).** TX (эмуляция/отправка ключа) не реализован.
- `main.cpp` стоило бы разнести по модулям; в CC1101Manager остался legacy-декодер.
- `smart-gate-frontend/build/` — артефакт сборки фронта, UI правится в `smart-gate-frontend/` и пересобирается (`./upload.sh`).

## Стиль

Комментарии и логи — на русском, как в коде. Без временных костылей, искать корневую причину. Перед «готово» — проверять реальным запуском/логами, а не только сборкой.

## Imported Claude Cowork project instructions
