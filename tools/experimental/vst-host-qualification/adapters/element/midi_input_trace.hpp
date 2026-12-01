// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <array>
#include <cstdint>
#include <mutex>
namespace mhac {
struct MidiTrace {
    static constexpr int eventCapacity = 256, byteCapacity = 16;
    struct Event { std::uint64_t frame{}; int offset{}, size{}; std::array<unsigned char, byteCapacity> bytes{}; };
    struct Snapshot {
        std::array<Event, eventCapacity> events{};
        std::uint64_t total{};
        int captured{};
        bool overflow{}, complete{};
    };
    void begin(std::uint64_t frameBase) {
        std::lock_guard<std::mutex> lock(mutex);
        base = frameBase; data = {};
    }
    void observe(std::uint64_t blockStart, int blockFrames, int offset,
                 const unsigned char* bytes, int size) {
        std::lock_guard<std::mutex> lock(mutex);
        ++data.total;
        if (blockStart < base || blockFrames <= 0 || offset < 0 || offset >= blockFrames ||
            !bytes || size < 1 || size > byteCapacity || data.captured >= eventCapacity) {
            data.overflow = true; return;
        }
        const auto relative = blockStart - base;
        if (relative > UINT64_MAX - static_cast<std::uint64_t>(offset)) {
            data.overflow = true; return;
        }
        const auto frame = relative + static_cast<std::uint64_t>(offset);
        if (data.captured && frame < data.events[data.captured - 1].frame) {
            data.overflow = true; return;
        }
        auto& event = data.events[data.captured++];
        event.frame = frame; event.offset = offset; event.size = size;
        for (int i = 0; i < size; ++i) event.bytes[i] = bytes[i];
    }
    Snapshot finish(std::uint64_t completedEvents, std::uint64_t completedFrames) {
        std::lock_guard<std::mutex> lock(mutex);
        data.complete = !data.overflow && data.total == completedEvents &&
                        static_cast<std::uint64_t>(data.captured) == completedEvents &&
                        (!data.captured || data.events[data.captured - 1].frame < completedFrames);
        return data;
    }
private:
    std::mutex mutex; // offline hardware-free diagnostic only; never used by stock app
    std::uint64_t base{};
    Snapshot data{};
};
}
