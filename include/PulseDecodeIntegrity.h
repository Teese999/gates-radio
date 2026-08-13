#ifndef PULSE_DECODE_INTEGRITY_H
#define PULSE_DECODE_INTEGRITY_H

#include <stdint.h>

// Поколение непрерывного RF-потока. Любая потеря импульсов делает результат,
// собранный текущим drain-проходом, недостоверным.
class PulseDecodeIntegrity {
public:
    PulseDecodeIntegrity() : generation(0) {}

    uint32_t beginDrain() const {
        return generation;
    }

    inline __attribute__((always_inline)) void markOverrun() {
        generation++;
    }

    bool candidateIsSafe(uint32_t drainGeneration) const {
        return generation == drainGeneration;
    }

private:
    volatile uint32_t generation;
};

#endif // PULSE_DECODE_INTEGRITY_H
