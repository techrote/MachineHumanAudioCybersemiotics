#pragma once
#include "foundry.hpp"
#include <cstring>
#include <vector>

namespace mhac::tts::foundry3 {
// Non-real-time, little-endian, versioned authored-state format. No raw
// object/padding bytes, no runtime cursors/filter state, no unbounded reader.
using Bytes=std::vector<std::uint8_t>;
inline constexpr std::size_t maxStateBytes=65536;
struct Writer {
    Bytes data{};
    void u8(unsigned v) {data.push_back(static_cast<std::uint8_t>(v));}
    void u32(std::uint32_t v) {for(unsigned i=0;i<4;++i)u8((v>>(8*i))&255u);}
    void real(double v) {
        static_assert(sizeof(double)==8&&std::numeric_limits<double>::is_iec559,"IEEE binary64 required");
        std::uint64_t bits=0;std::memcpy(&bits,&v,8);
        for(unsigned i=0;i<8;++i)u8(static_cast<unsigned>((bits>>(8*i))&255u));
    }
    void phrase(const PhraseDocument& p) {
        const auto b=encode_phrase_wire(p);data.insert(data.end(),b.begin(),b.end());
    }
    void patch(const Patch& p) {
        real(p.pitch);real(p.pan);real(p.gain);real(p.character);real(p.rate);u8(static_cast<unsigned>(p.excitation));
    }
    void magic(const char* s) {for(unsigned i=0;i<4;++i)u8(static_cast<unsigned>(s[i]));}
};
struct Reader {
    const Bytes& data;
    std::size_t pos=0;
    bool ok=true;
    unsigned u8() {
        if(pos>=data.size()){ok=false;return 0;}
        return data[pos++];
    }
    std::uint32_t u32() {
        std::uint32_t v=0;for(unsigned i=0;i<4;++i)v|=std::uint32_t(u8())<<(8*i);return v;
    }
    double real() {
        std::uint64_t bits=0;for(unsigned i=0;i<8;++i)bits|=std::uint64_t(u8())<<(8*i);
        double v=0;std::memcpy(&v,&bits,8);return v;
    }
    bool magic(const char* s) {
        for(unsigned i=0;i<4;++i)if(u8()!=static_cast<unsigned>(s[i]))return false;
        return ok;
    }
    bool phrase(PhraseDocument& p) {
        PhraseWireBytes b{};
        for(auto& v:b)v=static_cast<std::uint8_t>(u8());
        // PH02 boolean canonicality is stricter here than legacy reader.
        return ok&&b[19]<=1&&decode_phrase_wire(b,p);
    }
    bool patch(Patch& p) {
        p.pitch=real();p.pan=real();p.gain=real();p.character=real();p.rate=real();
        p.excitation=static_cast<Excitation>(u8());return ok&&p.valid();
    }
    bool done() const {return ok&&pos==data.size();}
};
inline bool authored_phrase_valid(const PhraseDocument& p) noexcept {
    if(!p.valid())return false;
    for(auto ph:p.phones)if(static_cast<unsigned>(ph)>static_cast<unsigned>(Phone::Ng))return false;
    return true;
}
inline bool score_valid(const Score& s) noexcept {
    if(!s.generation||s.count==0||s.count>capacity)return false;
    for(unsigned i=0;i<s.count;++i) {
        const auto& l=s.lanes[i];
        if(!authored_phrase_valid(l.phrase)||!l.patch.valid()||!in(l.delayMs,0,60000))return false;
    }
    return true;
}
inline Bytes encode_score(const Score& s) {
    if(!score_valid(s))return {};
    Writer w{};w.magic("PP01");w.u32(s.generation);w.u8(s.count);
    for(unsigned i=0;i<s.count;++i) {
        const auto& l=s.lanes[i];w.phrase(l.phrase);w.patch(l.patch);w.real(l.delayMs);
    }
    return w.data;
}
inline bool decode_score(const Bytes& b,Score& result) {
    if(b.size()>maxStateBytes)return false;
    Reader r{b};Score s{};
    if(!r.magic("PP01"))return false;
    s.generation=r.u32();s.count=r.u8();
    if(!s.generation||!s.count||s.count>capacity)return false;
    for(unsigned i=0;i<s.count;++i) {
        auto& l=s.lanes[i];
        if(!r.phrase(l.phrase)||!r.patch(l.patch))return false;
        l.delayMs=r.real();
    }
    if(!r.done()||!score_valid(s))return false;
    result=s;return true;
}
inline bool scenario_valid(const Scenario& s) noexcept {
    if(!s.generation||!s.roleCount||s.roleCount>roleCapacity||s.count>eventCapacity)return false;
    for(unsigned i=0;i<s.roleCount;++i) {
        const auto& r=s.roles[i];
        if(!r.patch.valid()||r.note>127||static_cast<unsigned>(r.style)>5)return false;
    }
    for(const auto& p:s.rules.statement)if(!authored_phrase_valid(p))return false;
    for(const auto& p:s.rules.relation)if(!authored_phrase_valid(p))return false;
    for(unsigned i=0;i<s.count;++i) {
        const auto& e=s.events[i];
        if(static_cast<unsigned>(e.intent)>4||static_cast<unsigned>(e.knowledge)>2||
           (i&&e.atMs<s.events[i-1].atMs))return false;
        if(e.overridePhrase&&!authored_phrase_valid(e.phrase))return false;
        // Rejected/unresolved authored events remain serializable, not lost.
    }
    return true;
}
inline Bytes encode_scenario(const Scenario& s) {
    if(!scenario_valid(s))return {};
    Writer w{};w.magic("SV01");w.u32(s.generation);w.u8(s.roleCount);w.u8(s.count);
    for(unsigned i=0;i<s.roleCount;++i) {
        const auto& r=s.roles[i];w.patch(r.patch);w.u8(static_cast<unsigned>(r.style));w.u8(r.note);
    }
    for(const auto& p:s.rules.statement)w.phrase(p);
    for(const auto& p:s.rules.relation)w.phrase(p);
    for(unsigned i=0;i<s.count;++i) {
        const auto& e=s.events[i];w.u32(e.id);w.u32(e.target);w.u32(e.atMs);w.u32(e.source);
        w.u8(static_cast<unsigned>(e.intent));w.u8(static_cast<unsigned>(e.knowledge));w.u8(e.overridePhrase?1:0);
        if(e.overridePhrase)w.phrase(e.phrase);
    }
    return w.data;
}
inline bool decode_scenario(const Bytes& b,Scenario& result) {
    if(b.size()>maxStateBytes)return false;
    Reader r{b};Scenario s{};
    if(!r.magic("SV01"))return false;
    s.generation=r.u32();s.roleCount=r.u8();s.count=r.u8();
    if(!s.generation||!s.roleCount||s.roleCount>roleCapacity||s.count>eventCapacity)return false;
    for(unsigned i=0;i<s.roleCount;++i) {
        auto& role=s.roles[i];if(!r.patch(role.patch))return false;
        role.style=static_cast<Style>(r.u8());role.note=static_cast<std::uint8_t>(r.u8());
    }
    for(auto& p:s.rules.statement)if(!r.phrase(p))return false;
    for(auto& p:s.rules.relation)if(!r.phrase(p))return false;
    for(unsigned i=0;i<s.count;++i) {
        auto& e=s.events[i];e.id=r.u32();e.target=r.u32();e.atMs=r.u32();e.source=r.u32();
        e.intent=static_cast<Intent>(r.u8());e.knowledge=static_cast<Knowledge>(r.u8());
        const auto flag=r.u8();if(flag>1)return false;e.overridePhrase=flag!=0;
        if(e.overridePhrase&&!r.phrase(e.phrase))return false;
    }
    if(!r.done()||!scenario_valid(s))return false;
    result=s;return true;
}
} // namespace mhac::tts::foundry3
