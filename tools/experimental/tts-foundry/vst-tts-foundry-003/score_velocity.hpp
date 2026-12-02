#pragma once

// Historical M5 offline MIDI score normalization (Windows revision 10).
// The CSV reader rejects velocities outside [0,127]. Do not use this
// policy for arbitrary live VST3 events, which are already normalized.
namespace mhac::tts::foundry3 {
constexpr float historical_score_velocity(unsigned velocity) noexcept {
    return static_cast<float>(velocity) * 0x1.020408p-7f;
}
static_assert(historical_score_velocity(0) == 0.f);
static_assert(historical_score_velocity(127) == 1.f);
static_assert(historical_score_velocity(72) == 0x1.224488p-1f);
}
