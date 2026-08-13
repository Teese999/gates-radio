#ifndef RF_FRAME_DEDUP_POLICY_H
#define RF_FRAME_DEDUP_POLICY_H

#include <stdint.h>

// Декодированные кадры обязан видеть командный слой: только он различает
// удержание кнопки и второе нажатие. На уровне приёмника подавляем лишь RAW-шум.
inline bool shouldSuppressRfFrame(
    bool decoded,
    uint32_t currentHash,
    uint32_t previousHash,
    uint32_t elapsedMs,
    uint32_t rawSuppressMs) {
    if(decoded || previousHash == 0 || elapsedMs >= rawSuppressMs) return false;
    if(currentHash == previousHash) return true;

    const uint32_t difference = currentHash > previousHash
                                    ? currentHash - previousHash
                                    : previousHash - currentHash;
    const uint32_t tolerance = previousHash > 100000 ? previousHash / 100 : 1000;
    return difference < tolerance;
}

#endif // RF_FRAME_DEDUP_POLICY_H
