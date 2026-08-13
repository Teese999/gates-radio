# Momentum-Style CC1101 RX Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the ESP32 packet-gated CC1101 receive path with a continuous Momentum-style pulse stream that decodes the real CAME 24-bit key `0x00FD852B`.

**Architecture:** A fixed-capacity SPSC ring transfers packed level/duration values from the GDO0 ISR to the Arduino loop. A small, host-testable glue filter reproduces Momentum's `<30 µs or same level` merge rule, then feeds every normalized pulse continuously to the existing multi-decoder. `ProtoCAME` is phase-aligned with Momentum; the old linear RAW buffer remains diagnostics-only and never controls the interrupt lifecycle.

**Tech Stack:** ESP32 Arduino, RadioLib 6.6, C++17 headers, PlatformIO, Python `unittest`, host `c++`, HTTP OTA.

## Global Constraints

- Run the first OTA on `20 kbps / 58 kHz`; if stream HIL proves that profile still produces false decodes, replan to the full Momentum AM650 register preset as a second isolated change.
- ISR code performs no allocation, logging, SPI, `String`, or protocol decoding.
- Stream capacity is exactly 4096 packed 32-bit entries (16 KiB static RAM).
- Overrun invalidates partial protocol state and increments diagnostics; it never publishes a partial key.
- Existing key matching, NVS, relay, GSM, Wi-Fi, and frontend behavior must not change.
- Completion requires live `CAME / 24 / 0x00FD852B`, not only unit tests or a successful build.

---

### Task 1: Host-Testable Momentum Pulse Filter

**Files:**
- Create: `include/PulseStreamFilter.h`
- Create: `tests/cpp/test_pulse_stream_filter.cpp`
- Create: `tests/test_rf_pipeline.py`

**Interfaces:**
- Produces: `struct FilteredPulse { bool level; uint32_t duration; };`
- Produces: `class PulseStreamFilter` with `reset()` and `feed(bool level, uint32_t duration, FilteredPulse& emitted) -> bool`.
- Contract: `feed()` returns true only when `emitted` contains the completed previous pulse.

- [ ] **Step 1: Write the failing glue-filter test**

The host fixture feeds literal pulses `500L, 20H, 300L, 640H, 320L`. It asserts emitted output `820L, 640H`, proving that a short opposite spike is absorbed and same-level fragments merge.

```cpp
PulseStreamFilter filter(30);
std::vector<FilteredPulse> output;
for(const auto pulse : input) {
    FilteredPulse emitted{};
    if(filter.feed(pulse.level, pulse.duration, emitted)) output.push_back(emitted);
}
assert(output[0].level == false && output[0].duration == 820);
assert(output[1].level == true && output[1].duration == 640);
```

- [ ] **Step 2: Run RED**

Run: `python3 -m unittest tests.test_rf_pipeline.RfPipelineHostTests.test_momentum_filter_glues_short_spike`

Expected: FAIL because `PulseStreamFilter.h` does not exist.

- [ ] **Step 3: Implement the minimal filter**

The class owns only threshold, pending pulse and initialized state. It adds a new duration when `duration < threshold || level == pending.level`; otherwise it emits pending and replaces it with the new pulse.

- [ ] **Step 4: Run GREEN and the whole host test module**

Run: `python3 -m unittest tests.test_rf_pipeline -v`

Expected: PASS with strict alternating output and no framework mocks.

### Task 2: Momentum-Accurate CAME Decoder

**Files:**
- Modify: `include/protocols/ProtoCAME.h`
- Modify: `tests/cpp/test_pulse_stream_filter.cpp`
- Test: `tests/test_rf_pipeline.py`

**Interfaces:**
- Consumes: existing `ProtoCAME::feed(bool, unsigned long)` and `getResult()`.
- Produces: exact Momentum phases `Reset → FoundStart → SaveDur → CheckDur` using LOW→HIGH pairs.

- [ ] **Step 1: Add a failing real-code waveform test**

Generate a literal CAME waveform independently from the decoder rules: `24320L`, `320H`, then for each MSB-first bit of `0xFD852B`, `640L+320H` for 1 or `320L+640H` for 0, followed by `2000L`. Assert `ready`, protocol `CAME`, 24 bits, data `0xFD852B`.

- [ ] **Step 2: Run RED against current ProtoCAME**

Run: `python3 -m unittest tests.test_rf_pipeline.RfPipelineHostTests.test_came_fd852b_matches_momentum_waveform`

Expected: FAIL with wrong/not-ready result because the current decoder pairs HIGH→LOW.

- [ ] **Step 3: Port the four Momentum phases minimally**

After header, accept only a short HIGH start. Save each LOW duration, compare it with the following HIGH, append 0 for `320L+640H`, append 1 for `640L+320H`, and emit only on long LOW with one of 12/18/24/25/42 bits.

- [ ] **Step 4: Run GREEN plus mutation cases**

Run: `python3 -m unittest tests.test_rf_pipeline -v`

Expected: PASS for `0xFD852B`; reversed pair ordering and truncated 23-bit frames remain rejected.

### Task 3: Continuous ISR-to-Decoder Stream

**Files:**
- Modify: `include/CC1101Manager.h`
- Modify: `src/CC1101Manager.cpp`
- Modify: `tests/cpp/test_pulse_stream_filter.cpp`
- Test: `tests/test_rf_pipeline.py`

**Interfaces:**
- Produces ISR helpers `enqueuePulseFromIsr(bool level, uint32_t duration)` and main-loop `drainPulseStream()` as private static behavior.
- Produces packed ring state: `uint32_t pulseStream[4096]`, monotonic volatile write/read indices, and volatile overrun flag.
- Consumes `PulseStreamFilter` and `SubGhzMultiDecoder::feed()`.

- [ ] **Step 1: Extend RED tests for bounded stream behavior**

Test a host `PulseRing<8>` fixture: seven entries preserve order; the eighth reports full; reset discards queued entries. The production mutation caught is accepting overwritten/out-of-order pulses after overrun.

- [ ] **Step 2: Run RED**

Run: `python3 -m unittest tests.test_rf_pipeline.RfPipelineHostTests.test_ring_rejects_overwrite_and_preserves_order`

Expected: FAIL because the ring abstraction is absent.

- [ ] **Step 3: Implement `PulseRing` in `PulseStreamFilter.h`**

Use a power-of-two fixed array with single producer/single consumer indices and no dynamic allocation. `push()` returns false when next write equals read; `pop()` returns false when empty; `discard()` sets read to write.

- [ ] **Step 4: Integrate the ring into `CC1101Manager`**

Remove the dead ring/RT globals. ISR enqueues every non-zero measured interval and never detaches because of RAW length. `checkReceived()` always calls `drainPulseStream()` before checking publication. Drain handles overrun first, resets filter and all decoders, then filters and immediately feeds every emitted pulse.

- [ ] **Step 5: Separate decoded publication from RAW framing**

Extract existing result conversion/filter/dedup into a private helper taking `SubGhzDecoderResult`, current RSSI, and a diagnostic snapshot. RAW storage becomes a rolling diagnostic frame populated from filtered pulses; reaching 1023 begins a new diagnostic frame without stopping GDO0 or re-feeding pulses.

- [ ] **Step 6: Run host and existing regression tests**

Run: `python3 -m unittest discover -s tests -v`

Expected: all tests PASS.

### Task 4: Stream Diagnostics Contract

**Files:**
- Modify: `include/CC1101Manager.h`
- Modify: `src/CC1101Manager.cpp`
- Modify: `src/main.cpp`
- Modify: `tests/test_remote_diagnostics.py`

**Interfaces:**
- Extends `CC1101Diagnostics` with `streamQueued`, `streamOverruns`, `filteredPulses`, `sameLevelMerges`, `shortPulseMerges`, and `decoderResets`.
- Extends `GET /api/cc1101/diagnostics` with integer fields of the same names.

- [ ] **Step 1: Add failing API-contract assertions**

For every new field, assert exact `int` type and non-negative value. Add invariant: adjacent tokens in `last.preview` must alternate levels when at least two tokens exist.

- [ ] **Step 2: Run RED against the live/current API test**

Run: `python3 -m unittest tests.test_remote_diagnostics.RemoteDiagnosticsTests.test_cc1101_diagnostics_exposes_stream_health -v`

Expected: FAIL because the six stream fields are missing.

- [ ] **Step 3: Implement counters and JSON serialization**

Update counters only at their owning boundary: ISR overrun, filter merge, filtered emission, decoder reset. Snapshot multi-byte volatile fields inside the existing critical section. Serialize without changing existing field meanings.

- [ ] **Step 4: Run local regression tests**

Run: `python3 -m unittest discover -s tests -v`

Expected: host behavior tests PASS; live endpoint test may retain its documented pre-OTA failure only.

### Task 5: Build, OTA, and Hardware Acceptance

**Files:**
- Modify: `tasks/todo.md`
- Modify: `tasks/lessons.md` only for newly observed behavior
- Update generated local graph: `graphify-out/`

**Interfaces:**
- Consumes: `.pio/build/esp32dev/firmware.bin` and `http://192.168.0.68/api/ota/firmware`.
- Produces: live proof `CAME / 24 / 0x00FD852B` and stable boot diagnostics.

- [ ] **Step 1: Run fresh full verification**

Run: `python3 -m unittest discover -s tests -v && platformio run`

Expected: zero failures and PlatformIO `SUCCESS`; record RAM/flash percentages.

- [ ] **Step 2: Capture pre-OTA boot identity and upload once**

Read `/api/system/info`, save `bootId`, POST multipart field `update` with `.pio/build/esp32dev/firmware.bin` to `/api/ota/firmware`, and do not retry an ambiguous upload automatically.

- [ ] **Step 3: Prove the new firmware booted**

Poll until HTTP returns, require changed `bootId`, `cc1101Initialized=true`, `cc1101Stage=ready`, and increasing uptime across at least three requests.

- [ ] **Step 4: Inspect idle stream invariants**

Read diagnostics twice. Require no reboot, nondecreasing counters, and strictly alternating H/L tokens in filtered preview. Overruns may occur under local RF noise but must increment `decoderResets` and must not publish a key.

- [ ] **Step 5: Perform real CAME HIL**

Ask for one two-second hold of the physical CAME remote. Require diagnostics and/or key event to report protocol `CAME`, bitLength `24`, code decimal/hex equal to `0x00FD852B`.

- [ ] **Step 6: Document and commit only after proof**

Mark `tasks/todo.md` checkboxes, add measured review results, update the graph with `/graphify . --update --obsidian`, inspect `git diff --check`, and commit the complete implementation only after HIL succeeds.

### Task 6: HIL-Driven AM650 Register Parity

- [x] **Step 1: Record first-OTA failure evidence**

The continuous pipeline restored alternating levels and emitted CAME/24 results, but idle
noise produced >10,000 ring overrun writes and many random CAME values. No `0xFD852B` was
observed, so the hybrid 20/58 profile failed acceptance.

- [x] **Step 2: Add RED tests for exact Momentum register/public configuration**

Require IOCFG0/PKTCTRL0/MDMCFG2-4/AGC values from Momentum and live API 3.79372/650.

- [ ] **Step 3: Apply the full AM650 register preset and prevent boot-time overrides**

- [ ] **Step 4: Rebuild, OTA once, compare idle edge/overrun rate, and repeat exact CAME HIL**
