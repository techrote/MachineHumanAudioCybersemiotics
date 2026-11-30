#pragma once
#include "logos.hpp"
#include "articulum.hpp"
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>

namespace mhac::tts {

template<std::size_t N>
using Patch = std::array<float,N>;
using LogosPatch = Patch<7>;
using ArticulumPatch = Patch<7>;

inline constexpr LogosPatch logosDefaults{{.5f,(1.f-.35f)/(3.f-.35f),0.f,.5f,.65f,0.f,.75f}};
inline constexpr ArticulumPatch articulumDefaults{{.5f,.5f,.25f,.08f,.05f,.5f,.8f}};

inline float unit(float x) noexcept { return std::isfinite(x)?std::clamp(x,0.f,1.f):0.f; }
inline unsigned phrase_index(float x) noexcept { return static_cast<unsigned>(std::lround(unit(x)*7.f)); }

inline LogosParameters logos_parameters(const LogosPatch& q) noexcept {
    LogosParameters p{};
    p.pitchSemitones=-24.f+48.f*unit(q[0]);
    p.rate=.35f+2.65f*unit(q[1]);
    p.whisper=unit(q[2]);
    p.formantShiftSemitones=-18.f+36.f*unit(q[3]);
    p.articulation=unit(q[4]);
    p.gain=unit(q[6]);
    return p;
}
inline ArticulumParameters articulum_parameters(const ArticulumPatch& q) noexcept {
    ArticulumParameters p{};
    p.tongueFront=unit(q[0]);p.tongueHeight=unit(q[1]);p.lipRound=unit(q[2]);
    p.aspiration=unit(q[3]);p.nasal=unit(q[4]);p.pitchSemitones=-24.f+48.f*unit(q[5]);p.gain=unit(q[6]);
    return p;
}

template<std::size_t N>
using StateBytes=std::array<std::uint8_t,4+4*N>;

template<std::size_t N>
inline StateBytes<N> encode_patch(const Patch<N>& p, const std::array<std::uint8_t,4>& magic) noexcept {
    StateBytes<N> b{}; for(unsigned i=0;i<4;++i)b[i]=magic[i];
    for(std::size_t i=0;i<N;++i){
        float x=unit(p[i]);std::uint32_t u=0;std::memcpy(&u,&x,4);
        for(unsigned j=0;j<4;++j)b[4+i*4+j]=static_cast<std::uint8_t>((u>>(8*j))&255u);
    }
    return b;
}
template<std::size_t N>
inline bool decode_patch(const StateBytes<N>& b, Patch<N>& p, const std::array<std::uint8_t,4>& magic) noexcept {
    for(unsigned i=0;i<4;++i)if(b[i]!=magic[i])return false;
    Patch<N> q{};
    for(std::size_t i=0;i<N;++i){
        std::uint32_t u=0;for(unsigned j=0;j<4;++j)u|=std::uint32_t(b[4+i*4+j])<<(8*j);
        float x=0;std::memcpy(&x,&u,4);if(!std::isfinite(x)||x<0.f||x>1.f)return false;q[i]=x;
    }
    p=q;return true;
}
inline auto encode_logos(const LogosPatch& p) noexcept { return encode_patch(p,{{'L','G','0','1'}}); }
inline auto encode_articulum(const ArticulumPatch& p) noexcept { return encode_patch(p,{{'A','R','0','1'}}); }
inline bool decode_logos(const StateBytes<7>& b,LogosPatch& p) noexcept {return decode_patch(b,p,{{'L','G','0','1'}});}
inline bool decode_articulum(const StateBytes<7>& b,ArticulumPatch& p) noexcept {return decode_patch(b,p,{{'A','R','0','1'}});}


struct LogosProjectState {
    LogosPatch patch=logosDefaults;
    PhraseDocument phrase=make_program_document(0);
};
inline LogosProjectState logos_project_defaults() noexcept { return {}; }

constexpr std::size_t kLogosProjectStateBytes=876;
using LogosProjectBytes=std::array<std::uint8_t,kLogosProjectStateBytes>;

inline void put_u16(LogosProjectBytes& b,std::size_t& o,std::uint16_t v) noexcept {b[o++]=std::uint8_t(v&255u);b[o++]=std::uint8_t(v>>8);}
inline void put_i16(LogosProjectBytes& b,std::size_t& o,std::int16_t v) noexcept {put_u16(b,o,static_cast<std::uint16_t>(v));}
inline void put_u32(LogosProjectBytes& b,std::size_t& o,std::uint32_t v) noexcept {for(unsigned j=0;j<4;++j)b[o++]=std::uint8_t((v>>(8*j))&255u);}
inline void put_f32(LogosProjectBytes& b,std::size_t& o,float x) noexcept {std::uint32_t u=0;std::memcpy(&u,&x,4);put_u32(b,o,u);}
inline bool get_u16(const LogosProjectBytes& b,std::size_t& o,std::uint16_t& v) noexcept {if(o+2>b.size())return false;v=std::uint16_t(b[o])|(std::uint16_t(b[o+1])<<8);o+=2;return true;}
inline bool get_i16(const LogosProjectBytes& b,std::size_t& o,std::int16_t& v) noexcept {std::uint16_t u=0;if(!get_u16(b,o,u))return false;v=static_cast<std::int16_t>(u);return true;}
inline bool get_u32(const LogosProjectBytes& b,std::size_t& o,std::uint32_t& v) noexcept {if(o+4>b.size())return false;v=0;for(unsigned j=0;j<4;++j)v|=std::uint32_t(b[o++])<<(8*j);return true;}
inline bool get_f32(const LogosProjectBytes& b,std::size_t& o,float& x) noexcept {std::uint32_t u=0;if(!get_u32(b,o,u))return false;std::memcpy(&x,&u,4);return std::isfinite(x);}

inline LogosProjectBytes encode_logos_project(const LogosProjectState& state) noexcept {
    LogosProjectBytes b{};std::size_t o=0;b[o++]='L';b[o++]='G';b[o++]='0';b[o++]='2';
    for(float x:state.patch)put_f32(b,o,unit(x));
    const auto& d=state.phrase;put_u32(b,o,d.generation);put_u16(b,o,d.count);put_u16(b,o,d.textBytes);b[o++]=static_cast<std::uint8_t>(d.mode);b[o++]=d.truncated?1u:0u;put_u16(b,o,d.unsupported);
    for(char c:d.text)b[o++]=static_cast<std::uint8_t>(c);
    for(Phone p:d.phones)b[o++]=static_cast<std::uint8_t>(p);
    for(const auto& p:d.performance)put_u16(b,o,p.durationMs);
    for(const auto& p:d.performance)b[o++]=static_cast<std::uint8_t>(p.stress);
    for(const auto& p:d.performance)put_i16(b,o,p.pitchCents);
    return b;
}

inline bool decode_logos_project(const LogosProjectBytes& b,LogosProjectState& state) noexcept {
    if(b[0]!='L'||b[1]!='G'||b[2]!='0'||b[3]!='2')return false;
    std::size_t o=4;LogosProjectState out{};
    for(auto& x:out.patch)if(!get_f32(b,o,x)||x<0.f||x>1.f)return false;
    auto& d=out.phrase;if(!get_u32(b,o,d.generation)||!get_u16(b,o,d.count)||!get_u16(b,o,d.textBytes))return false;
    if(o+2>b.size())return false;
    d.mode=static_cast<PhrasePlaybackMode>(b[o++]);d.truncated=b[o++]!=0;if(!get_u16(b,o,d.unsupported))return false;
    if(o+d.text.size()>b.size())return false;
    for(auto& c:d.text)c=static_cast<char>(b[o++]);
    if(o+d.phones.size()>b.size())return false;
    for(auto& p:d.phones){const auto v=b[o++];if(v>static_cast<std::uint8_t>(Phone::Ng))return false;p=static_cast<Phone>(v);}
    for(auto& p:d.performance)if(!get_u16(b,o,p.durationMs))return false;
    if(o+d.performance.size()>b.size())return false;
    for(auto& p:d.performance)p.stress=static_cast<std::int8_t>(b[o++]);
    for(auto& p:d.performance)if(!get_i16(b,o,p.pitchCents))return false;
    if(o!=b.size()||!d.valid())return false;
    state=out;return true;
}

inline LogosProjectState logos_project_from_legacy(const LogosPatch& patch) noexcept {
    LogosProjectState s{};s.patch=patch;s.phrase=make_program_document(phrase_index(patch[5]),1);return s;
}


struct ArticulumProjectState {
    ArticulumPatch patch=articulumDefaults;
    PhraseDocument phrase=make_program_document(0);
    ArticulationPlan plan=plan_articulation(phrase);
    bool automatic=false;
};
inline ArticulumProjectState articulum_project_defaults() noexcept { return {}; }

constexpr std::size_t kArticulumProjectStateV2Bytes=888;
using ArticulumProjectBytesV2=std::array<std::uint8_t,kArticulumProjectStateV2Bytes>;
constexpr std::size_t kArticulumProjectStateBytes=kArticulumProjectStateV2Bytes+kArticulationWireBytes;
using ArticulumProjectBytes=std::array<std::uint8_t,kArticulumProjectStateBytes>;

template<std::size_t N>
inline void art_project_put_u32(std::array<std::uint8_t,N>& b,std::size_t& o,std::uint32_t v) noexcept {
    for(unsigned j=0;j<4;++j) b[o++]=static_cast<std::uint8_t>((v>>(8*j))&255u);
}
template<std::size_t N>
inline void art_project_put_f32(std::array<std::uint8_t,N>& b,std::size_t& o,float x) noexcept {
    std::uint32_t u=0;
    std::memcpy(&u,&x,4);
    art_project_put_u32(b,o,u);
}
template<std::size_t N>
inline bool art_project_get_u32(const std::array<std::uint8_t,N>& b,std::size_t& o,std::uint32_t& v) noexcept {
    if(o+4>b.size()) return false;
    v=0;
    for(unsigned j=0;j<4;++j) v|=std::uint32_t(b[o++])<<(8*j);
    return true;
}
template<std::size_t N>
inline bool art_project_get_f32(const std::array<std::uint8_t,N>& b,std::size_t& o,float& x) noexcept {
    std::uint32_t u=0;
    if(!art_project_get_u32(b,o,u)) return false;
    std::memcpy(&x,&u,4);
    return std::isfinite(x);
}

inline ArticulumProjectBytesV2 encode_articulum_project_v2(const ArticulumProjectState& state) noexcept {
    ArticulumProjectBytesV2 b{};
    std::size_t o=0;
    b[o++]='A';b[o++]='R';b[o++]='0';b[o++]='2';
    for(float x:state.patch) art_project_put_f32(b,o,unit(x));
    b[o++]=state.automatic?1u:0u;
    b[o++]=0;b[o++]=0;b[o++]=0;
    const auto phrase=encode_phrase_wire(state.phrase);
    std::copy(phrase.begin(),phrase.end(),b.begin()+static_cast<std::ptrdiff_t>(o));
    return b;
}

inline bool decode_articulum_project_v2(const ArticulumProjectBytesV2& b,ArticulumProjectState& state) noexcept {
    if(b[0]!='A'||b[1]!='R'||b[2]!='0'||b[3]!='2') return false;
    std::size_t o=4;
    ArticulumProjectState out{};
    for(auto& x:out.patch){
        if(!art_project_get_f32(b,o,x)||x<0.f||x>1.f) return false;
    }
    if(o+4>b.size()||b[o]>1) return false;
    out.automatic=b[o++]!=0;
    o+=3;
    if(o+kPhraseWireBytes!=b.size()) return false;
    PhraseWireBytes wire{};
    std::copy_n(b.begin()+static_cast<std::ptrdiff_t>(o),wire.size(),wire.begin());
    if(!decode_phrase_wire(wire,out.phrase)) return false;
    out.plan=plan_articulation(out.phrase);
    if(!out.plan.valid()) return false;
    state=out;
    return true;
}

inline ArticulumProjectBytes encode_articulum_project(const ArticulumProjectState& state) noexcept {
    ArticulumProjectBytes b{};
    std::size_t o=0;
    b[o++]='A';b[o++]='R';b[o++]='0';b[o++]='3';
    for(float x:state.patch) art_project_put_f32(b,o,unit(x));
    b[o++]=state.automatic?1u:0u;
    b[o++]=0;b[o++]=0;b[o++]=0;
    const auto phrase=encode_phrase_wire(state.phrase);
    std::copy(phrase.begin(),phrase.end(),b.begin()+static_cast<std::ptrdiff_t>(o));
    o+=phrase.size();
    const auto plan=encode_articulation_wire(state.plan);
    std::copy(plan.begin(),plan.end(),b.begin()+static_cast<std::ptrdiff_t>(o));
    return b;
}

inline bool decode_articulum_project(const ArticulumProjectBytes& b,ArticulumProjectState& state) noexcept {
    if(b[0]!='A'||b[1]!='R'||b[2]!='0'||b[3]!='3') return false;
    std::size_t o=4;
    ArticulumProjectState out{};
    for(auto& x:out.patch){
        if(!art_project_get_f32(b,o,x)||x<0.f||x>1.f) return false;
    }
    if(o+4>b.size()||b[o]>1) return false;
    out.automatic=b[o++]!=0;
    o+=3;
    if(o+kPhraseWireBytes+kArticulationWireBytes!=b.size()) return false;
    PhraseWireBytes phraseWire{};
    std::copy_n(b.begin()+static_cast<std::ptrdiff_t>(o),phraseWire.size(),phraseWire.begin());
    o+=phraseWire.size();
    ArticulationWireBytes planWire{};
    std::copy_n(b.begin()+static_cast<std::ptrdiff_t>(o),planWire.size(),planWire.begin());
    o+=planWire.size();
    if(o!=b.size()||!decode_phrase_wire(phraseWire,out.phrase)||!decode_articulation_wire(planWire,out.plan)) return false;
    if(out.plan.generation!=out.phrase.generation||out.plan.mode!=out.phrase.mode||out.plan.count!=out.phrase.count) return false;
    state=out;
    return true;
}

inline ArticulumProjectState articulum_project_from_legacy(const ArticulumPatch& patch) noexcept {
    ArticulumProjectState state{};
    state.patch=patch;
    state.automatic=false;
    return state;
}

} // namespace mhac::tts
