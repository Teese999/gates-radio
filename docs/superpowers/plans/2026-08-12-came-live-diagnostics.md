# CAME Live Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Добавить пассивный RF-снимок через HTTP, выполнить OTA и локализовать отказ реального CAME 24 bit.

**Architecture:** ISR считает фронты и завершённые буферы; основной цикл сохраняет снимок последнего буфера и этап раннего выхода. `main.cpp` только сериализует копию снимка в JSON.

**Tech Stack:** ESP32 Arduino, RadioLib, ArduinoJson, Python `unittest`, PlatformIO, HTTP OTA.

## Global Constraints

- Не менять RF-пороги, конфигурацию CC1101, порядок декодеров и `ProtoCAME`.
- Endpoint только `GET`; диагностика не сохраняется в NVS.
- В ISR запрещены `String`, выделения памяти и сериализация.
- OTA подтверждать новым `bootId`, контрактом API и стабильным uptime.

---

### Task 1: Зафиксировать RED-контракт

**Files:**
- Modify: `tests/test_remote_diagnostics.py`

**Interfaces:**
- Consumes: `SMART_GATE_URL`, существующая функция `get_json(path)`.
- Produces: тест `GET /api/cc1101/diagnostics` с точными полями и типами.

- [ ] Добавить тест полей `totalEdges`, `completedCaptures`, `activePulses` и вложенного `last`.
- [ ] Запустить тест на `http://192.168.0.68`; ожидать HTTP 404.

### Task 2: Реализовать пассивный снимок

**Files:**
- Modify: `include/CC1101Manager.h`
- Modify: `src/CC1101Manager.cpp`
- Modify: `src/main.cpp`

**Interfaces:**
- Produces: `CC1101Diagnostics CC1101Manager::getDiagnostics()`.
- Produces: `GET /api/cc1101/diagnostics` с контрактом из дизайна.

- [ ] Добавить `CC1101Diagnostics` и статическое состояние снимка.
- [ ] Инкрементировать в ISR только `totalEdges`/`completedCaptures`.
- [ ] В `checkReceived()` записывать RAW-preview, кандидат декодера и каждый ранний outcome.
- [ ] Сериализовать копию снимка в `handleCC1101Diagnostics()` и зарегистрировать GET route.
- [ ] Собрать прошивку и прогнать локальные тесты.

### Task 3: OTA и живой CAME

**Files:**
- Modify: `tasks/todo.md`
- Modify: `tasks/lessons.md`

**Interfaces:**
- Consumes: `.pio/build/esp32dev/firmware.bin`, `http://192.168.0.68/api/ota/firmware`.
- Produces: доказанный этап отказа CAME и следующий единичный тест исправления.

- [ ] Сохранить старый `bootId`, загрузить firmware по OTA один раз.
- [ ] Дождаться нового `bootId`, проверить API и пользовательские данные.
- [ ] Снять baseline diagnostics, попросить 3–5 нажатий CAME и прочитать новый снимок.
- [ ] Зафиксировать корневой этап в lessons/todo; не менять декодер в этой итерации.
