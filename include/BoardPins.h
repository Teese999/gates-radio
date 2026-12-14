#pragma once

// ESP32 DevKit, ревизия с внешним питанием 5 В. GPIO управляют ключами активным высоким уровнем.
namespace BoardPins {
constexpr int Up = 25;
constexpr int Down = 26;
constexpr int Light = 27;
constexpr int FeedbackA = 32;  // Резерв ADC1, до выбора датчика не опрашивается
constexpr int FeedbackB = 33;

constexpr int RadioCS = 21;
constexpr int RadioGDO0 = 19;
constexpr int RadioGDO2 = 23;
constexpr int RadioSCK = 18;
constexpr int RadioMISO = 5;
constexpr int RadioMOSI = 22;
}
