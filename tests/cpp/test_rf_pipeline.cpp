#include <cstdlib>
#include <cstring>
#include <iostream>
#include <vector>

#include "PulseStreamFilter.h"
#include "LongRangeOokPreset.h"
#include "PulseDecodeIntegrity.h"
#include "RfCommandDebouncer.h"
#include "RfFrameDedupPolicy.h"
#include "protocols/ProtoCAME.h"
#include "protocols/ProtoGateTx.h"
#include "protocols/ProtoNiceFlo.h"
#include "protocols/ProtoNeroRadio.h"
#include "protocols/ProtoBatch2.h"
#include "SubGhzDecoder.h"

namespace {

[[noreturn]] void fail(const char* message) {
    std::cerr << message << '\n';
    std::exit(1);
}

void require(bool condition, const char* message) {
    if(!condition) fail(message);
}

void testMomentumFilter() {
    const FilteredPulse input[] = {
        {false, 500},
        {true, 20},
        {false, 300},
        {true, 640},
        {false, 320},
    };

    PulseStreamFilter filter(30);
    std::vector<FilteredPulse> output;
    for(const auto& pulse : input) {
        FilteredPulse emitted{};
        if(filter.feed(pulse.level, pulse.duration, emitted)) output.push_back(emitted);
    }

    require(output.size() == 2, "filter must emit exactly two completed pulses");
    require(!output[0].level && output[0].duration == 820, "short spike must merge into LOW");
    require(output[1].level && output[1].duration == 640, "next HIGH must stay intact");
}

void testPulseRing() {
    PulseRing<8> ring;
    for(uint32_t value = 1; value <= 8; value++) {
        require(ring.push(value), "ring must accept its full declared capacity");
    }
    require(!ring.push(9), "ring must reject overwrite when full");

    for(uint32_t expected = 1; expected <= 8; expected++) {
        uint32_t actual = 0;
        require(ring.pop(actual), "ring must preserve every queued entry");
        require(actual == expected, "ring must preserve FIFO order");
    }

    require(ring.push(42), "ring must be reusable after draining");
    ring.discard();
    uint32_t discarded = 0;
    require(!ring.pop(discarded), "discard must remove queued entries");
}

void testRfCommandDebouncer() {
    constexpr uint32_t quietGapMs = 500;
    RfCommandDebouncer debouncer(quietGapMs);

    require(debouncer.accept(0xFD852B, 1000), "first RF frame must create a gate command");
    require(!debouncer.accept(0xFD852B, 1080), "repeat inside one RF burst must be ignored");
    require(!debouncer.accept(0xFD852B, 1400), "long hold must keep extending the quiet window");
    require(!debouncer.accept(0xFD852B, 1899), "499 ms of silence is still the same press");
    require(debouncer.accept(0xFD852B, 2399), "500 ms of silence must create a new press");

    require(debouncer.accept(0xA5B, 2400), "a different trusted key must command immediately");

    RfCommandDebouncer learnedKey(quietGapMs);
    learnedKey.observe(0xFD852B, 3000);
    require(!learnedKey.accept(0xFD852B, 3080),
            "remaining frames of the learning press must not move the gate");
    require(learnedKey.accept(0xFD852B, 3580),
            "a new press after learning and a quiet gap must command the gate");

    RfCommandDebouncer rollover(quietGapMs);
    require(rollover.accept(0xFD852B, UINT32_MAX - 100), "first frame near millis rollover must pass");
    require(!rollover.accept(0xFD852B, 50), "burst spanning millis rollover must stay coalesced");
    require(rollover.accept(0xFD852B, 550), "quiet gap after millis rollover must pass");
}

void testPulseDecodeIntegrityRejectsCandidateAfterOverrun() {
    PulseDecodeIntegrity integrity;
    const uint32_t cleanDrain = integrity.beginDrain();
    require(integrity.candidateIsSafe(cleanDrain), "candidate must be safe before pulse loss");

    integrity.markOverrun();
    require(!integrity.candidateIsSafe(cleanDrain),
            "candidate assembled across a stream overrun must be rejected");

    const uint32_t recoveredDrain = integrity.beginDrain();
    require(integrity.candidateIsSafe(recoveredDrain),
            "new drain after reset must use the current stream generation");
}

void testDecodedFramesReachCommandDebouncer() {
    require(!shouldSuppressRfFrame(true, 0x12345678, 0x12345678, 80, 3000),
            "decoded repeats must reach the command-layer quiet-gap filter");
    require(shouldSuppressRfFrame(false, 0x12345678, 0x12345678, 80, 3000),
            "exact RAW noise repeat must stay suppressed at receiver level");
    require(!shouldSuppressRfFrame(false, 0x12345678, 0x12345678, 3000, 3000),
            "RAW repeat at the suppression boundary must be published");
}

void testLongRangeOokPreset() {
    const Cc1101RegisterSetting expected[] = {
        {0x02, 0x0D}, {0x03, 0x47}, {0x08, 0x32}, {0x0B, 0x06},
        {0x14, 0x00}, {0x13, 0x00}, {0x12, 0x30}, {0x11, 0x32},
        {0x10, 0x67}, {0x18, 0x18}, {0x19, 0x18}, {0x1D, 0x40},
        {0x1C, 0x00}, {0x1B, 0x03}, {0x20, 0xFB}, {0x22, 0x11},
        {0x21, 0xB6},
    };
    require(LONG_RANGE_OOK_REGISTER_COUNT == sizeof(expected) / sizeof(expected[0]),
            "Momentum AM270 must contain the complete 17-register preset");
    for(size_t i = 0; i < LONG_RANGE_OOK_REGISTER_COUNT; i++) {
        require(LONG_RANGE_OOK_REGISTERS[i].address == expected[i].address,
                "Momentum AM270 register order/address mismatch");
        require(LONG_RANGE_OOK_REGISTERS[i].value == expected[i].value,
                "Momentum AM270 register value mismatch");
        for(size_t j = i + 1; j < LONG_RANGE_OOK_REGISTER_COUNT; j++) {
            require(LONG_RANGE_OOK_REGISTERS[i].address != LONG_RANGE_OOK_REGISTERS[j].address,
                    "Momentum AM270 must not contain duplicate register addresses");
        }
    }
    require(longRangeOokRegisterValue(0x02) == 0x0D, "IOCFG0 must expose async DATA");
    require(longRangeOokRegisterValue(0x03) == 0x47,
            "long-range OOK must retain the ADC with the narrow-band FIFO threshold");
    require(longRangeOokRegisterValue(0x08) == 0x32, "PKTCTRL0 must use async continuous mode");
    require(longRangeOokRegisterValue(0x10) == 0x67,
            "long-range OOK must select Momentum's 270 kHz RX bandwidth");
    require(longRangeOokRegisterValue(0x11) == 0x32, "MDMCFG3 must select 3.79372 kBaud");
    require(longRangeOokRegisterValue(0x12) == 0x30, "MDMCFG2 must select ASK/OOK without sync");
    require(longRangeOokRegisterValue(0x1B) == 0x03,
            "Momentum AM270 must use its 24 dB magnitude target");
    require(longRangeOokRegisterValue(0x1D) == 0x40,
            "Momentum AM270 must use its low-hysteresis AGC");
    require(LONG_RANGE_OOK_BIT_RATE_KBPS > 3.79f && LONG_RANGE_OOK_BIT_RATE_KBPS < 3.80f,
            "public bitrate must match register preset");
    require(LONG_RANGE_OOK_RX_BANDWIDTH_KHZ > 270.8f &&
                LONG_RANGE_OOK_RX_BANDWIDTH_KHZ < 270.9f,
            "public bandwidth must match register preset");
    require(LONG_RANGE_OOK_FREQ_DEVIATION_KHZ == 5.2f,
            "public deviation must remain the fixed OOK API value");
    require(longRangeOokSettingsMatch(3.79372f, 5.2f, 270.833333f),
            "exact long-range OOK values must be accepted");
    require(!longRangeOokSettingsMatch(20.0f, 5.2f, 650.0f),
            "mutable bitrate must not be accepted");
    require(!longRangeOokSettingsMatch(3.79372f, 5.2f, 650.0f),
            "mutable RX bandwidth must not be accepted");
}

void feedCameFrame(ProtoCAME& decoder, uint32_t code, int bits, bool reversePairs = false) {
    decoder.feed(false, 24320);
    decoder.feed(true, 320);
    for(int bit = bits - 1; bit >= 0; bit--) {
        const bool one = ((code >> bit) & 1U) != 0;
        const unsigned long low = one ? 640 : 320;
        const unsigned long high = one ? 320 : 640;
        if(reversePairs) {
            decoder.feed(true, high);
            decoder.feed(false, low);
        } else {
            decoder.feed(false, low);
            decoder.feed(true, high);
        }
    }
    decoder.feed(false, 2000);
}

void testCameFd852b() {
    ProtoCAME decoder;
    decoder.reset();
    feedCameFrame(decoder, 0x00FD852B, 24);
    const auto result = decoder.getResult();
    require(result.ready, "Momentum CAME waveform must be decoded");
    require(std::strcmp(result.protocol, "CAME") == 0, "protocol must be CAME");
    require(result.bitCount == 24, "CAME frame must contain 24 bits");
    require(result.data == 0x00FD852B, "CAME code must equal FD852B");
}

void testCameRejectsTruncatedFrame() {
    ProtoCAME decoder;
    decoder.reset();
    feedCameFrame(decoder, 0x007EC295, 23);
    require(!decoder.getResult().ready, "23-bit CAME frame must be rejected");
}

void testCameRejectsReversedPairs() {
    ProtoCAME decoder;
    decoder.reset();
    feedCameFrame(decoder, 0x00FD852B, 24, true);
    require(!decoder.getResult().ready, "HIGH-to-LOW pairs must not decode as Momentum CAME");
}

template <typename Decoder>
void feedLowHighFrame(
    Decoder& decoder,
    uint64_t code,
    int bits,
    unsigned long headerLow,
    unsigned long startHigh,
    unsigned long shortDuration,
    unsigned long longDuration) {
    decoder.feed(false, headerLow);
    decoder.feed(true, startHigh);
    for(int bit = bits - 1; bit >= 0; bit--) {
        const bool one = ((code >> bit) & 1ULL) != 0;
        decoder.feed(false, one ? longDuration : shortDuration);
        decoder.feed(true, one ? shortDuration : longDuration);
    }
}

template <typename Decoder>
void requireDecoded(
    Decoder& decoder,
    const char* protocol,
    int bitCount,
    uint64_t data,
    const char* readyMessage) {
    const auto result = decoder.getResult();
    require(result.ready, readyMessage);
    require(std::strcmp(result.protocol, protocol) == 0, "decoded protocol name must match");
    require(result.bitCount == bitCount, "decoded bit count must match");
    require(result.data == data, "decoded data must match the generated key");
}

void testNiceFloMomentumWaveform() {
    constexpr uint64_t code = 0xB6D;
    ProtoNiceFlo decoder;
    decoder.reset();
    feedLowHighFrame(decoder, code, 12, 700 * 36, 700, 700, 1400);
    feedLowHighFrame(decoder, code, 12, 700 * 36, 700, 700, 1400);
    requireDecoded(decoder, "Nice FLO", 12, code, "Momentum Nice FLO waveform must decode");
}

void testGateTxMomentumWaveform() {
    constexpr uint64_t code = 0xC35A7E;
    ProtoGateTx decoder;
    decoder.reset();
    feedLowHighFrame(decoder, code, 24, 350 * 49, 700, 350, 700);
    feedLowHighFrame(decoder, code, 24, 350 * 49, 700, 350, 700);
    requireDecoded(decoder, "GateTX", 24, code, "Momentum GateTX waveform must decode");
}

template <typename Decoder>
void feedNeroRadioFrame(Decoder& decoder, uint64_t code, int bits) {
    for(int pulse = 0; pulse < 49; pulse++) {
        decoder.feed(true, 200);
        decoder.feed(false, 200);
    }
    decoder.feed(true, 830);
    decoder.feed(false, 200);
    for(int bit = bits - 1; bit >= 0; bit--) {
        const bool one = ((code >> bit) & 1ULL) != 0;
        decoder.feed(true, one ? 400 : 200);
        decoder.feed(false, bit == 0 ? 4600 : (one ? 200 : 400));
    }
}

void testNeroRadioMomentumWaveform() {
    constexpr uint64_t code = 0x12A5C39E57B4D6ULL;
    ProtoNeroRadio decoder;
    decoder.reset();
    feedNeroRadioFrame(decoder, code, 56);
    requireDecoded(decoder, "Nero Radio", 56, code, "Momentum Nero Radio waveform must decode");
}

void testHoltekMomentumWaveform() {
    constexpr uint64_t code = 0x5A35C67E42ULL;
    ProtoHoltek decoder;
    decoder.reset();
    feedLowHighFrame(decoder, code, 40, 430 * 36, 430, 430, 870);
    feedLowHighFrame(decoder, code, 40, 430 * 36, 430, 430, 870);
    requireDecoded(decoder, "Holtek", 40, code, "Momentum Holtek waveform must decode");
}

template <typename Decoder>
void feedClemsaFrame(Decoder& decoder, uint64_t code) {
    for(int bit = 17; bit >= 0; bit--) {
        const bool one = ((code >> bit) & 1ULL) != 0;
        decoder.feed(true, one ? 2695 : 385);
        decoder.feed(false, bit == 0 ? ((one ? 385 : 2695) + 2695 * 7) : (one ? 385 : 2695));
    }
}

void testClemsaMomentumWaveform() {
    constexpr uint64_t code = 0x2B5A3;
    ProtoClemsa decoder;
    decoder.reset();
    feedClemsaFrame(decoder, code);
    feedClemsaFrame(decoder, code);
    requireDecoded(decoder, "Clemsa", 18, code, "Momentum Clemsa waveform must decode");
}

void testDoitrandMomentumWaveform() {
    constexpr uint64_t code = 0x1235A7C9DULL;
    ProtoDoitrand decoder;
    decoder.reset();
    feedLowHighFrame(decoder, code, 37, 400 * 62, 700, 400, 1100);
    feedLowHighFrame(decoder, code, 37, 400 * 62, 700, 400, 1100);
    requireDecoded(decoder, "Doitrand", 37, code, "Momentum Doitrand waveform must decode");
}

class MultiDecoderSink {
    SubGhzMultiDecoder decoder;

public:
    SubGhzDecoderResult result{};

    void feed(bool level, unsigned long duration) {
        const auto candidate = decoder.feed(level, duration);
        if(!result.ready && candidate.ready) result = candidate;
    }
};

template <typename Decoder>
void feedPrincetonRepeat(Decoder& decoder, uint64_t code, int bits, unsigned long te = 600) {
    for(int bit = bits - 1; bit >= 0; bit--) {
        const bool one = ((code >> bit) & 1ULL) != 0;
        decoder.feed(true, one ? te * 3 : te);
        decoder.feed(false, one ? te : te * 3);
    }
    decoder.feed(true, te);
    decoder.feed(false, te * 30);
}

void testPrincetonRequiresExactRepeated24BitFrames() {
    ProtoPrinceton decoder;
    decoder.reset();
    feedPrincetonRepeat(decoder, 0x6D39A5, 24);
    feedPrincetonRepeat(decoder, 0x6D39A5, 24);
    require(!decoder.getResult().ready, "Princeton must confirm the same decoded frame twice");
    feedPrincetonRepeat(decoder, 0x6D39A5, 24);
    requireDecoded(decoder, "Princeton", 24, 0x6D39A5, "third transmitted repeat must confirm Princeton");

    ProtoPrinceton tooLong;
    tooLong.reset();
    for(int repeat = 0; repeat < 4; repeat++) feedPrincetonRepeat(tooLong, 0x35A94A5, 26);
    require(!tooLong.getResult().ready, "26-bit OOK must never be labeled Princeton");
}

void requireMultiDecoded(
    MultiDecoderSink& sink,
    const char* protocol,
    int bitCount,
    uint64_t data,
    const char* readyMessage) {
    require(sink.result.ready, readyMessage);
    if(std::strcmp(sink.result.protocol, protocol) != 0 || sink.result.bitCount != bitCount ||
       sink.result.data != data) {
        std::cerr << "actual=" << (sink.result.protocol ? sink.result.protocol : "null")
                  << " bits=" << sink.result.bitCount << " data=0x" << std::hex
                  << sink.result.data << std::dec << '\n';
    }
    require(std::strcmp(sink.result.protocol, protocol) == 0, "multi-decoder must choose exact protocol");
    require(sink.result.bitCount == bitCount, "multi-decoder bit count must match");
    require(sink.result.data == data, "multi-decoder data must match");
}

void testMultiDecoderMomentumWaveforms() {
    {
        MultiDecoderSink sink;
        // Momentum encoder starts with data; the trailing guard synchronizes
        // Princeton for the next repeat. Generic fallback must not preempt it
        // after the first frame.
        for(int repeat = 0; repeat < 3; repeat++) feedPrincetonRepeat(sink, 0x6D39A5, 24);
        requireMultiDecoded(
            sink, "Princeton", 24, 0x6D39A5, "Princeton TE600 must not be stolen by CAME");
    }
    {
        MultiDecoderSink sink;
        feedLowHighFrame(sink, 0xB6D, 12, 700 * 36, 700, 700, 1400);
        feedLowHighFrame(sink, 0xB6D, 12, 700 * 36, 700, 700, 1400);
        requireMultiDecoded(sink, "Nice FLO", 12, 0xB6D, "multi-decoder must decode Nice FLO");
    }
    {
        MultiDecoderSink sink;
        feedLowHighFrame(sink, 0xC35A7E, 24, 350 * 49, 700, 350, 700);
        feedLowHighFrame(sink, 0xC35A7E, 24, 350 * 49, 700, 350, 700);
        requireMultiDecoded(sink, "GateTX", 24, 0xC35A7E, "multi-decoder must decode GateTX");
    }
    {
        MultiDecoderSink sink;
        feedLowHighFrame(sink, 0xC35A7E, 24, 340 * 49, 680, 340, 680);
        feedLowHighFrame(sink, 0xC35A7E, 24, 340 * 49, 680, 340, 680);
        requireMultiDecoded(
            sink, "GateTX", 24, 0xC35A7E, "jittered GateTX must not be stolen by Princeton");
    }
    {
        MultiDecoderSink sink;
        feedNeroRadioFrame(sink, 0x12A5C39E57B4D6ULL, 56);
        requireMultiDecoded(
            sink, "Nero Radio", 56, 0x12A5C39E57B4D6ULL, "multi-decoder must decode Nero Radio");
    }
    {
        MultiDecoderSink sink;
        feedLowHighFrame(sink, 0x5A35C67E42ULL, 40, 430 * 36, 430, 430, 870);
        feedLowHighFrame(sink, 0x5A35C67E42ULL, 40, 430 * 36, 430, 430, 870);
        requireMultiDecoded(sink, "Holtek", 40, 0x5A35C67E42ULL, "multi-decoder must decode Holtek");
    }
    {
        MultiDecoderSink sink;
        feedClemsaFrame(sink, 0x2B5A3);
        feedClemsaFrame(sink, 0x2B5A3);
        requireMultiDecoded(sink, "Clemsa", 18, 0x2B5A3, "multi-decoder must decode Clemsa");
    }
    {
        MultiDecoderSink sink;
        feedLowHighFrame(sink, 0x1235A7C9DULL, 37, 400 * 62, 700, 400, 1100);
        feedLowHighFrame(sink, 0x1235A7C9DULL, 37, 400 * 62, 700, 400, 1100);
        requireMultiDecoded(
            sink, "Doitrand", 37, 0x1235A7C9DULL, "multi-decoder must decode Doitrand");
    }
}

} // namespace

int main(int argc, char** argv) {
    if(argc != 2) fail("one test name is required");
    if(std::strcmp(argv[1], "filter") == 0) testMomentumFilter();
    else if(std::strcmp(argv[1], "ring") == 0) testPulseRing();
    else if(std::strcmp(argv[1], "rf_command_debounce") == 0) testRfCommandDebouncer();
    else if(std::strcmp(argv[1], "pulse_decode_integrity") == 0) testPulseDecodeIntegrityRejectsCandidateAfterOverrun();
    else if(std::strcmp(argv[1], "decoded_frame_publication") == 0) testDecodedFramesReachCommandDebouncer();
    else if(std::strcmp(argv[1], "long_range_ook") == 0) testLongRangeOokPreset();
    else if(std::strcmp(argv[1], "came") == 0) testCameFd852b();
    else if(std::strcmp(argv[1], "came_truncated") == 0) testCameRejectsTruncatedFrame();
    else if(std::strcmp(argv[1], "came_reversed") == 0) testCameRejectsReversedPairs();
    else if(std::strcmp(argv[1], "nice_flo") == 0) testNiceFloMomentumWaveform();
    else if(std::strcmp(argv[1], "gate_tx") == 0) testGateTxMomentumWaveform();
    else if(std::strcmp(argv[1], "nero_radio") == 0) testNeroRadioMomentumWaveform();
    else if(std::strcmp(argv[1], "holtek") == 0) testHoltekMomentumWaveform();
    else if(std::strcmp(argv[1], "clemsa") == 0) testClemsaMomentumWaveform();
    else if(std::strcmp(argv[1], "doitrand") == 0) testDoitrandMomentumWaveform();
    else if(std::strcmp(argv[1], "multi_momentum") == 0) testMultiDecoderMomentumWaveforms();
    else if(std::strcmp(argv[1], "princeton_strict") == 0) testPrincetonRequiresExactRepeated24BitFrames();
    else fail("unknown test name");
    return 0;
}
