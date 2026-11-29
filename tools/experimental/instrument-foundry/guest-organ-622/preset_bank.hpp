#pragma once
#include "borrowed_score.hpp"
namespace guest_bank {
inline constexpr std::array<const char*,6> names{{"01 Quoted Fifth","02 Reversed Guest","03 Spectral Arch","04 FM Octave Pair","05 Spectral Lattice","06 Slow FM Choir"}};
inline constexpr char cid[]="5CB726D194DA4CEFAE0F5035B66D1478";
inline guest::control::State state(unsigned k){return guest::control::encode(borrowed::params(borrowed::score.at(k)));}
}
