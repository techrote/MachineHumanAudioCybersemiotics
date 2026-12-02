#pragma once
#include <array>
#include <cstdint>

namespace mhac::tts::foundry3 {
// Creative audition recipes: ordinary authored PP01/FV01 state, no new IDs.
struct CanonSpecimen {
    const char* name;
    unsigned preset;
    const char* canon;
    const char* shape;
    std::array<unsigned,3> pitches;
    unsigned velocity;
};
inline constexpr std::array<CanonSpecimen,2> canonSpecimens{{
    {"tidal-staircase",8,"canon 255 120 4 0 1","shape 255 .30 .65 -.85 .85",{60,57,62},84},
    {"glass-reversal",9,"canon 255 90 3 7 -1","shape 255 .65 .30 .85 -.85",{55,62,58},88}
}};
inline constexpr std::uint32_t canonSpecimenRate=48000;
inline constexpr std::uint32_t canonSpecimenFrames=12*canonSpecimenRate;
struct CanonSpecimenNote {
    std::uint32_t frame,on,channel,pitch,velocity,id;
};
inline constexpr std::array<CanonSpecimenNote,48> canon_specimen_notes(const CanonSpecimen& recipe) noexcept {
    std::array<CanonSpecimenNote,48> notes{};
    unsigned n=0;
    for(unsigned phrase=0;phrase<3;++phrase) {
        const auto start=4*canonSpecimenRate*phrase;
        for(unsigned lane=0;lane<8;++lane)
            notes[n++]={start,1,lane,recipe.pitches[phrase],recipe.velocity+4*(lane%4),phrase*8+lane+1};
        for(unsigned lane=0;lane<8;++lane)
            notes[n++]={start+3*canonSpecimenRate,0,lane,recipe.pitches[phrase],0,phrase*8+lane+1};
    }
    return notes;
}
} // namespace mhac::tts::foundry3
