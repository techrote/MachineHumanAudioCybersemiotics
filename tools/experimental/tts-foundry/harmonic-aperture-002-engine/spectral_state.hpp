#pragma once
#include "performance.hpp"
#include <array>
#include <cstring>
#include <limits>

namespace mhac::tts::aperture_engine {
// APST v1: spectral TARGETS only. No score, notes, oscillator phase or host state.
// Fixed little-endian IEEE binary64; CRC-32 detects accidental corruption only.
struct SpectralTargets { double colour=0, opening=.5; };
using SpectralState = std::array<std::uint8_t,28>;
static_assert(sizeof(double)==8 && std::numeric_limits<double>::is_iec559);
inline std::uint32_t spectral_crc(const std::uint8_t* p,unsigned n) noexcept {
    std::uint32_t c=0xffffffffu;
    for(unsigned i=0;i<n;++i){c^=p[i];for(unsigned b=0;b<8;++b)c=(c>>1)^(0xedb88320u & (0u-(c&1u)));}
    return ~c;
}
inline bool valid_targets(SpectralTargets t) noexcept {
    return foundry3::in(t.colour,0,1)&&foundry3::in(t.opening,0,1);
}
inline bool encode_spectral(SpectralTargets t,SpectralState& out) noexcept {
    if(!valid_targets(t))return false;
    SpectralState b{'A','P','S','T',1,0,28,0};
    const double values[]={t.colour,t.opening};
    for(unsigned j=0;j<2;++j){std::uint64_t v;std::memcpy(&v,&values[j],8);for(unsigned i=0;i<8;++i)b[8+j*8+i]=std::uint8_t(v>>(8*i));}
    const auto crc=spectral_crc(b.data(),24);for(unsigned i=0;i<4;++i)b[24+i]=std::uint8_t(crc>>(8*i));
    out=b;return true;
}
inline bool decode_spectral(const std::uint8_t* p,std::size_t n,SpectralTargets& out) noexcept {
    if(!p||n!=28||p[0]!='A'||p[1]!='P'||p[2]!='S'||p[3]!='T'||p[4]!=1||p[5]!=0||p[6]!=28||p[7]!=0)return false;
    std::uint32_t crc=0;for(unsigned i=0;i<4;++i)crc|=std::uint32_t(p[24+i])<<(8*i);
    if(crc!=spectral_crc(p,24))return false;
    double values[2];for(unsigned j=0;j<2;++j){std::uint64_t v=0;for(unsigned i=0;i<8;++i)v|=std::uint64_t(p[8+j*8+i])<<(8*i);std::memcpy(&values[j],&v,8);}
    SpectralTargets t{values[0],values[1]};if(!valid_targets(t))return false;
    out=t;return true;
}
// Externally serialized audio ownership, identical to Performance::render.
// Do not call concurrently with process(), reset(), or score replacement.
inline bool capture_spectral(const Performance& engine,SpectralState& out) noexcept {
    return encode_spectral({engine.colour(),engine.opening()},out);
}
inline bool recall_spectral(Performance& engine,const std::uint8_t* p,std::size_t n) noexcept {
    SpectralTargets t;if(!decode_spectral(p,n,t))return false;
    Point c{0,t.colour},o{0,t.opening};return engine.render(nullptr,0,{&c,1},{&o,1});
}
}
