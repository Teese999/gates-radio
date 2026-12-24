#pragma once

// ESP32 DevKit, ревизия F с внешним питанием 5 В. GPIO управляют ключами активным высоким уровнем.
namespace BoardPins {
// GPIO2 и GPIO12 участвуют в загрузке. Не подключать внешние подтяжки к плюсу.
#ifdef GATE_PERF80
constexpr int Up = 2;          // H15 → F13
constexpr int Down = 4;        // K15 → G13
constexpr int RadioCS = 25;    // R18 → J3
constexpr int RadioMOSI = 26;  // R19 → I3
constexpr int RadioGDO2 = 27;  // R20 → H3
#else
constexpr int Up = 4;
constexpr int Down = 2;
constexpr int RadioCS = 21;
constexpr int RadioMOSI = 22;
constexpr int RadioGDO2 = 23;
#endif
constexpr int Light = 12;
constexpr int FeedbackA = 32;  // Резерв ADC1, до выбора датчика не опрашивается
constexpr int FeedbackB = 33;

constexpr int RadioGDO0 = 19;
constexpr int RadioSCK = 18;
constexpr int RadioMISO = 5;
}
