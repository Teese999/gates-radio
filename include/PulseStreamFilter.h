#pragma once

#include <cstddef>
#include <cstdint>

#if defined(ARDUINO_ARCH_ESP32)
#define PULSE_STREAM_IRAM_ATTR IRAM_ATTR
#else
#define PULSE_STREAM_IRAM_ATTR
#endif

struct FilteredPulse {
    bool level;
    uint32_t duration;
};

class PulseStreamFilter {
public:
    explicit PulseStreamFilter(uint32_t shortDurationUs = 30)
        : shortDurationUs(shortDurationUs) {}

    void reset() {
        initialized = false;
        pending = {false, 0};
    }

    bool feed(bool level, uint32_t duration, FilteredPulse& emitted) {
        if(!initialized) {
            pending = {level, duration};
            initialized = true;
            return false;
        }

        if(duration < shortDurationUs || pending.level == level) {
            if(duration < shortDurationUs) {
                shortMerges++;
            } else {
                sameLevelMerges++;
            }
            pending.duration += duration;
            return false;
        }

        emitted = pending;
        pending = {level, duration};
        return true;
    }

    uint32_t getShortMergeCount() const { return shortMerges; }
    uint32_t getSameLevelMergeCount() const { return sameLevelMerges; }

    void resetStatistics() {
        shortMerges = 0;
        sameLevelMerges = 0;
    }

private:
    uint32_t shortDurationUs;
    FilteredPulse pending{false, 0};
    bool initialized = false;
    uint32_t shortMerges = 0;
    uint32_t sameLevelMerges = 0;
};

template<size_t Capacity>
class PulseRing {
    static_assert(Capacity > 0, "PulseRing capacity must be positive");

public:
    bool PULSE_STREAM_IRAM_ATTR push(uint32_t value) {
        const uint32_t write = writeIndex;
        if(write - readIndex >= Capacity) return false;
        entries[write % Capacity] = value;
        writeIndex = write + 1;
        return true;
    }

    bool pop(uint32_t& value) {
        const uint32_t read = readIndex;
        if(read == writeIndex) return false;
        value = entries[read % Capacity];
        readIndex = read + 1;
        return true;
    }

    void discard() {
        readIndex = writeIndex;
    }

    size_t queued() const {
        return static_cast<size_t>(writeIndex - readIndex);
    }

private:
    uint32_t entries[Capacity]{};
    volatile uint32_t writeIndex = 0;
    volatile uint32_t readIndex = 0;
};

#undef PULSE_STREAM_IRAM_ATTR
