# Remote Hardware Diagnostics Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expose truthful CC1101 initialization and ESP32 reboot diagnostics over Wi-Fi and deploy them safely by OTA.

**Architecture:** `CC1101Manager` owns the radio initialization snapshot. `main.cpp` translates that snapshot plus ESP-IDF reset data into the two existing JSON endpoints. A live HTTP acceptance test verifies the device boundary before and after OTA.

**Tech Stack:** ESP32 Arduino, RadioLib 6.6, ArduinoJson 7, ESP-IDF reset API, Python `unittest`, PlatformIO.

## Global Constraints

- Do not connect USB while the board is powered from 220 V.
- Do not alter the `userdata` or SPIFFS partitions.
- Preserve all existing JSON fields and add diagnostics compatibly.
- Do not retry or otherwise change CC1101 runtime behavior in this change.

---

### Task 1: Live API acceptance test

**Files:**
- Create: `tests/test_remote_diagnostics.py`

**Interfaces:**
- Consumes: `GET /api/system/info`, `GET /api/cc1101/config`
- Produces: executable HTTP contract test selected by `SMART_GATE_URL`

- [x] Write tests asserting typed boot/reset fields and a self-consistent CC1101 status.
- [x] Run against `http://192.168.4.1` and confirm failure because diagnostics are absent.

### Task 2: CC1101 initialization snapshot

**Files:**
- Modify: `include/CC1101Manager.h`
- Modify: `src/CC1101Manager.cpp`

**Interfaces:**
- Produces: `isInitialized() -> bool`, `getInitError() -> int16_t`, `getInitStage() -> const char*`

- [x] Add the minimal state needed by the failing acceptance contract.
- [x] Record `begin`, RAW configuration and receive outcomes without changing radio behavior.

### Task 3: ESP32 and HTTP diagnostics

**Files:**
- Modify: `src/main.cpp`

**Interfaces:**
- Consumes: CC1101 snapshot and `esp_reset_reason()`
- Produces: compatible diagnostic JSON from both existing endpoints

- [x] Generate one boot ID in `setup()` and map all ESP-IDF reset reasons to stable strings.
- [x] Serialize boot/reset and CC1101 fields; make `status` truthful.
- [x] Add one persistent boot diagnostic line after SPIFFS becomes available.

### Task 4: Build, OTA and live verification

**Files:**
- Verify: `.pio/build/esp32dev/firmware.bin`
- Update: `tasks/todo.md`, `tasks/lessons.md`, `graphify-out/`

**Interfaces:**
- Consumes: OTA endpoint `/api/ota/firmware`
- Produces: remotely diagnosable running device

- [x] Run the live test after implementation to confirm the expected remaining pre-OTA failure.
- [x] Run `platformio run` and require exit code 0.
- [x] Upload only `firmware.bin` as multipart form data, then poll until the device returns.
- [x] Re-run acceptance tests and stability polling; compare key and phone counts.
- [x] Update the knowledge graph and record review evidence.
