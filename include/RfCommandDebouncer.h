#ifndef RF_COMMAND_DEBOUNCER_H
#define RF_COMMAND_DEBOUNCER_H

#include <stdint.h>

class RfCommandDebouncer {
public:
    explicit RfCommandDebouncer(uint32_t quietGapMs)
        : quietGapMs(quietGapMs), lastKeyCode(0), lastSeenMs(0), hasSeenFrame(false) {}

    bool accept(uint32_t keyCode, uint32_t nowMs) {
        const bool firstFrame = !hasSeenFrame;
        const bool differentKey = hasSeenFrame && keyCode != lastKeyCode;
        const bool quietGapElapsed = hasSeenFrame && (uint32_t)(nowMs - lastSeenMs) >= quietGapMs;

        observe(keyCode, nowMs);

        return firstFrame || differentKey || quietGapElapsed;
    }

    void observe(uint32_t keyCode, uint32_t nowMs) {
        lastKeyCode = keyCode;
        lastSeenMs = nowMs;
        hasSeenFrame = true;
    }

private:
    uint32_t quietGapMs;
    uint32_t lastKeyCode;
    uint32_t lastSeenMs;
    bool hasSeenFrame;
};

#endif // RF_COMMAND_DEBOUNCER_H
