#pragma once

// ESP32 DevKit, ревизия F с внешним питанием 5 В. GPIO управляют ключами активным высоким уровнем.
namespace BoardPins {
// GPIO2 и GPIO12 участвуют в загрузке. Не подключать внешние подтяжки к плюсу.
constexpr int Up = 4;
constexpr int Down = 2;
constexpr int Light = 12;
constexpr int FeedbackA = 32;  // ADC1_CH4 · напряжение, только при записи
constexpr int FeedbackB = 33;  // ADC1_CH5 · выход INA181A2

constexpr int RadioCS = 21;
constexpr int RadioGDO0 = 19;
constexpr int RadioGDO2 = 23;
constexpr int RadioSCK = 18;
constexpr int RadioMISO = 5;
constexpr int RadioMOSI = 22;
}
