#pragma once
#include <array>
#include <cmath>

namespace mhac::tts::foundry3 {
// Equal divisions of the octave, applied to selected lanes in ascending order.
// Returns offsets in semitones. No mutation on invalid or out-of-range input.
inline bool temperament_offsets(unsigned count, unsigned mask, unsigned divisions,
                                double root, int step, std::array<double,8>& result) noexcept {
    if(count==0 || count>8 || mask==0 || mask>=(1u<<count) ||
       divisions<5 || divisions>96 || !std::isfinite(root) || root< -24 || root>24 ||
       step< -96 || step>96) return false;
    auto next=result;
    unsigned rank=0;
    for(unsigned i=0;i<count;++i) if(mask&(1u<<i)) {
        const double pitch=root+12.0*double(rank)*double(step)/double(divisions);
        if(!std::isfinite(pitch)||pitch< -24||pitch>24) return false;
        next[i]=pitch;
        ++rank;
    }
    result=next;
    return true;
}
}
