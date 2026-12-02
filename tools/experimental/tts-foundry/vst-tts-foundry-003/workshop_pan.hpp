#pragma once
#include <array>

namespace mhac::tts::foundry3 {
// Authored workshop positions are part of the FV01 preset byte contract.
// These exact binary64 values come from the authenticated revision-10
// Windows workshop bank (artifact 15561704491). Do not recompute them with
// floating-point expressions or weaken finite-aware runtime arithmetic.
inline constexpr std::array<double,8> workshopPolyPan{{
    -0x1.ccccccccccccdp-1, -0x1.4924924924925p-1,
    -0x1.8af8af8af8afap-2, -0x1.0750750750754p-3,
     0x1.075075075074cp-3,  0x1.8af8af8af8af6p-2,
     0x1.4924924924923p-1,  0x1.ccccccccccccbp-1}};
inline constexpr std::array<double,4> workshopSemanticPan{{
    -0x1.999999999999ap-1, -0x1.1111111111112p-2,
     0x1.1111111111110p-2,  0x1.999999999999ap-1}};
} // namespace mhac::tts::foundry3
