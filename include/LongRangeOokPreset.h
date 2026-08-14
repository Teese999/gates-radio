#pragma once

#include <cstddef>
#include <cstdint>

struct Cc1101RegisterSetting {
    uint8_t address;
    uint8_t value;
};

// Полный Momentum AM270 async OOK preset для фиксированной частоты 433,92 МГц.
// Полоса 270,83 кГц сохраняет запас на частотный уход дешёвых SAW-пультов,
// но даёт лучшую избирательность, чем прежний AM650.
// Source: Next-Flip/Momentum-Firmware commit 25a10b1931e3770730b11a937f219febc9fb014d.
static const Cc1101RegisterSetting LONG_RANGE_OOK_REGISTERS[] = {
    {0x02, 0x0D}, // IOCFG0: async serial data
    {0x03, 0x47}, // FIFOTHR: ADC retention, TX=33/RX=32
    {0x08, 0x32}, // PKTCTRL0: async continuous, no whitening
    {0x0B, 0x06}, // FSCTRL1: 152.34 kHz IF
    {0x14, 0x00}, // MDMCFG0: 25 kHz channel spacing
    {0x13, 0x00}, // MDMCFG1: 25 kHz channel spacing
    {0x12, 0x30}, // MDMCFG2: ASK/OOK, no preamble/sync
    {0x11, 0x32}, // MDMCFG3: 3.79372 kBaud
    {0x10, 0x67}, // MDMCFG4: 270.83 kHz RX bandwidth
    {0x18, 0x18}, // MCSM0: calibrate idle→RX/TX
    {0x19, 0x18}, // FOCCFG: frequency compensation disabled
    {0x1D, 0x40}, // AGCCTRL0: low hysteresis, 8-sample AGC
    {0x1C, 0x00}, // AGCCTRL1: RSSI to main target
    {0x1B, 0x03}, // AGCCTRL2: 24 dB magnitude target
    {0x20, 0xFB}, // WORCTRL
    {0x22, 0x11}, // FREND0
    {0x21, 0xB6}, // FREND1
};

static const size_t LONG_RANGE_OOK_REGISTER_COUNT =
    sizeof(LONG_RANGE_OOK_REGISTERS) / sizeof(LONG_RANGE_OOK_REGISTERS[0]);
static constexpr float LONG_RANGE_OOK_BIT_RATE_KBPS = 3.79372f;
static constexpr float LONG_RANGE_OOK_RX_BANDWIDTH_KHZ = 270.833333f;
static constexpr float LONG_RANGE_OOK_FREQ_DEVIATION_KHZ = 5.2f;

inline bool longRangeOokSettingsMatch(float bitRate, float frequencyDeviation, float rxBandwidth) {
    const float bitRateDiff = bitRate - LONG_RANGE_OOK_BIT_RATE_KBPS;
    const float deviationDiff = frequencyDeviation - LONG_RANGE_OOK_FREQ_DEVIATION_KHZ;
    const float bandwidthDiff = rxBandwidth - LONG_RANGE_OOK_RX_BANDWIDTH_KHZ;
    return bitRateDiff > -0.0005f && bitRateDiff < 0.0005f &&
           deviationDiff > -0.05f && deviationDiff < 0.05f &&
           bandwidthDiff > -0.1f && bandwidthDiff < 0.1f;
}

inline uint8_t longRangeOokRegisterValue(uint8_t address) {
    for(size_t i = 0; i < LONG_RANGE_OOK_REGISTER_COUNT; i++) {
        if(LONG_RANGE_OOK_REGISTERS[i].address == address) {
            return LONG_RANGE_OOK_REGISTERS[i].value;
        }
    }
    return 0xFF;
}
