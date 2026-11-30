#pragma once
#include "phrase_authoring.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <atomic>

namespace mhac::tts {

struct ArticulationFrame {
    float tongueFront=.5f;
    float tongueHeight=.5f;
    float lipRound=.2f;
    float aspiration=.05f;
    float nasal=0.f;
    float voicing=1.f;
    float fricative=0.f;
    float closure=0.f;
    float effort=.75f;
    std::int16_t pitchCents=0;
    std::uint16_t durationMs=100;
};

struct ArticulationPlan {
    std::uint32_t version=1;
    std::uint32_t generation=1;
    std::uint16_t count=0;
    PhrasePlaybackMode mode=PhrasePlaybackMode::OneShot;
    std::array<ArticulationFrame,96> frames{};
    bool valid() const noexcept {
        if(version!=1||generation==0||count==0||count>frames.size())return false;
        if(mode!=PhrasePlaybackMode::OneShot&&mode!=PhrasePlaybackMode::Loop)return false;
        for(std::size_t i=0;i<count;++i){const auto& f=frames[i];
            if(!std::isfinite(f.tongueFront)||!std::isfinite(f.tongueHeight)||!std::isfinite(f.lipRound)||!std::isfinite(f.aspiration)||!std::isfinite(f.nasal)||!std::isfinite(f.voicing)||!std::isfinite(f.fricative)||!std::isfinite(f.closure)||!std::isfinite(f.effort))return false;
            if(f.tongueFront<0||f.tongueFront>1||f.tongueHeight<0||f.tongueHeight>1||f.lipRound<0||f.lipRound>1||f.aspiration<0||f.aspiration>1||f.nasal<0||f.nasal>1||f.voicing<0||f.voicing>1||f.fricative<0||f.fricative>1||f.closure<0||f.closure>1||f.effort<0||f.effort>1||f.pitchCents<-2400||f.pitchCents>2400||f.durationMs<10||f.durationMs>4000)return false;
        }
        return true;
    }
};

inline ArticulationFrame articulation_for_phone(Phone phone,const PhonePerformance& perf) noexcept {
    const auto s=spec(phone);ArticulationFrame f{};
    f.tongueHeight=float(std::clamp((900.0-double(s.f1))/650.0,0.0,1.0));
    f.tongueFront=float(std::clamp((double(s.f2)-800.0)/1700.0,0.0,1.0));
    f.aspiration=std::clamp(s.noise,0.f,1.f);f.voicing=std::clamp(s.voiced,0.f,1.f);f.effort=float(std::clamp(.62+.003*double(perf.stress),.25,.98));
    f.pitchCents=perf.pitchCents;f.durationMs=perf.durationMs;
    switch(phone){
        case Phone::O: case Phone::U: f.lipRound=.82f;break;
        case Phone::W: f.lipRound=.92f;break;
        case Phone::M: f.lipRound=.45f;f.nasal=.92f;f.closure=.72f;break;
        case Phone::N: f.nasal=.88f;f.closure=.65f;break;
        case Phone::Ng:f.nasal=.95f;f.closure=.68f;f.tongueFront=.28f;break;
        case Phone::P: case Phone::B: f.closure=1.f;f.lipRound=.15f;break;
        case Phone::T: case Phone::D: f.closure=.96f;f.tongueFront=.82f;break;
        case Phone::K: case Phone::G: f.closure=.96f;f.tongueFront=.28f;f.tongueHeight=.82f;break;
        case Phone::F: case Phone::V: f.fricative=.72f;f.lipRound=.18f;break;
        case Phone::S: case Phone::Z: f.fricative=1.f;f.tongueFront=.88f;break;
        case Phone::Sh: f.fricative=.92f;f.tongueFront=.68f;f.lipRound=.36f;break;
        case Phone::Ch: case Phone::J: f.fricative=.82f;f.closure=.42f;f.tongueFront=.72f;break;
        case Phone::Th: f.fricative=.68f;f.tongueFront=.94f;break;
        case Phone::H: f.aspiration=.95f;f.voicing=.08f;break;
        case Phone::Pause:f.voicing=0;f.aspiration=0;f.fricative=0;f.effort=0;break;
        default:break;
    }
    return f;
}

inline ArticulationPlan plan_articulation(const PhraseDocument& phrase) noexcept {
    ArticulationPlan p{};p.generation=phrase.generation;p.count=phrase.count;p.mode=phrase.mode;
    for(std::size_t i=0;i<phrase.count;++i)p.frames[i]=articulation_for_phone(phrase.phones[i],phrase.performance[i]);
    return p;
}

inline ArticulationFrame interpolate_articulation(const ArticulationFrame& a,const ArticulationFrame& b,double t) noexcept {
    t=std::clamp(t,0.0,1.0);const auto f=[&](float x,float y){return float(double(x)+(double(y)-double(x))*t);};ArticulationFrame o{};
    o.tongueFront=f(a.tongueFront,b.tongueFront);o.tongueHeight=f(a.tongueHeight,b.tongueHeight);o.lipRound=f(a.lipRound,b.lipRound);o.aspiration=f(a.aspiration,b.aspiration);o.nasal=f(a.nasal,b.nasal);o.voicing=f(a.voicing,b.voicing);o.fricative=f(a.fricative,b.fricative);o.closure=f(a.closure,b.closure);o.effort=f(a.effort,b.effort);o.pitchCents=static_cast<std::int16_t>(std::lround(double(a.pitchCents)+(double(b.pitchCents)-double(a.pitchCents))*t));o.durationMs=a.durationMs;return o;
}


constexpr std::size_t kArticulationWireBytes=3856;
using ArticulationWireBytes=std::array<std::uint8_t,kArticulationWireBytes>;

inline void articulation_put_u16(ArticulationWireBytes& b,std::size_t& o,std::uint16_t v) noexcept {
    b[o++]=static_cast<std::uint8_t>(v&255u);
    b[o++]=static_cast<std::uint8_t>(v>>8);
}
inline void articulation_put_i16(ArticulationWireBytes& b,std::size_t& o,std::int16_t v) noexcept {
    articulation_put_u16(b,o,static_cast<std::uint16_t>(v));
}
inline void articulation_put_u32(ArticulationWireBytes& b,std::size_t& o,std::uint32_t v) noexcept {
    for(unsigned j=0;j<4;++j) b[o++]=static_cast<std::uint8_t>((v>>(8*j))&255u);
}
inline void articulation_put_f32(ArticulationWireBytes& b,std::size_t& o,float x) noexcept {
    std::uint32_t u=0;
    std::memcpy(&u,&x,4);
    articulation_put_u32(b,o,u);
}
inline bool articulation_get_u16(const ArticulationWireBytes& b,std::size_t& o,std::uint16_t& v) noexcept {
    if(o+2>b.size()) return false;
    v=std::uint16_t(b[o])|(std::uint16_t(b[o+1])<<8);
    o+=2;
    return true;
}
inline bool articulation_get_i16(const ArticulationWireBytes& b,std::size_t& o,std::int16_t& v) noexcept {
    std::uint16_t u=0;
    if(!articulation_get_u16(b,o,u)) return false;
    v=static_cast<std::int16_t>(u);
    return true;
}
inline bool articulation_get_u32(const ArticulationWireBytes& b,std::size_t& o,std::uint32_t& v) noexcept {
    if(o+4>b.size()) return false;
    v=0;
    for(unsigned j=0;j<4;++j) v|=std::uint32_t(b[o++])<<(8*j);
    return true;
}
inline bool articulation_get_f32(const ArticulationWireBytes& b,std::size_t& o,float& x) noexcept {
    std::uint32_t u=0;
    if(!articulation_get_u32(b,o,u)) return false;
    std::memcpy(&x,&u,4);
    return std::isfinite(x);
}

inline ArticulationWireBytes encode_articulation_wire(const ArticulationPlan& plan) noexcept {
    ArticulationWireBytes b{};
    std::size_t o=0;
    b[o++]='A';b[o++]='P';b[o++]='0';b[o++]='1';
    articulation_put_u32(b,o,plan.version);
    articulation_put_u32(b,o,plan.generation);
    articulation_put_u16(b,o,plan.count);
    b[o++]=static_cast<std::uint8_t>(plan.mode);
    b[o++]=0;
    for(const auto& frame:plan.frames){
        articulation_put_f32(b,o,frame.tongueFront);
        articulation_put_f32(b,o,frame.tongueHeight);
        articulation_put_f32(b,o,frame.lipRound);
        articulation_put_f32(b,o,frame.aspiration);
        articulation_put_f32(b,o,frame.nasal);
        articulation_put_f32(b,o,frame.voicing);
        articulation_put_f32(b,o,frame.fricative);
        articulation_put_f32(b,o,frame.closure);
        articulation_put_f32(b,o,frame.effort);
        articulation_put_i16(b,o,frame.pitchCents);
        articulation_put_u16(b,o,frame.durationMs);
    }
    return b;
}

inline bool decode_articulation_wire(const ArticulationWireBytes& b,ArticulationPlan& plan) noexcept {
    if(b[0]!='A'||b[1]!='P'||b[2]!='0'||b[3]!='1') return false;
    std::size_t o=4;
    ArticulationPlan out{};
    if(!articulation_get_u32(b,o,out.version) ||
       !articulation_get_u32(b,o,out.generation) ||
       !articulation_get_u16(b,o,out.count) ||
       o+2>b.size()) return false;
    out.mode=static_cast<PhrasePlaybackMode>(b[o++]);
    ++o;
    for(auto& frame:out.frames){
        if(!articulation_get_f32(b,o,frame.tongueFront) ||
           !articulation_get_f32(b,o,frame.tongueHeight) ||
           !articulation_get_f32(b,o,frame.lipRound) ||
           !articulation_get_f32(b,o,frame.aspiration) ||
           !articulation_get_f32(b,o,frame.nasal) ||
           !articulation_get_f32(b,o,frame.voicing) ||
           !articulation_get_f32(b,o,frame.fricative) ||
           !articulation_get_f32(b,o,frame.closure) ||
           !articulation_get_f32(b,o,frame.effort) ||
           !articulation_get_i16(b,o,frame.pitchCents) ||
           !articulation_get_u16(b,o,frame.durationMs)) return false;
    }
    if(o!=b.size()||!out.valid()) return false;
    plan=out;
    return true;
}

struct ArticulationCommand {
    PhraseCommandKind kind=PhraseCommandKind::Apply;
    std::uint32_t generation=1;
    PhraseDocument phrase{};
    ArticulationPlan plan{};
};

class ArticulationMailbox {
    std::array<ArticulationCommand,3> slots_{};
    std::atomic<unsigned> middle_{1};
    unsigned back_=2;
    unsigned front_=0;
    std::atomic<std::uint32_t> pending_{0};
    std::atomic<std::uint32_t> applied_{0};
    static constexpr unsigned dirty=4;
public:
    PhraseSubmitResult submit(const ArticulationCommand& command) noexcept {
        PhraseSubmitResult out{};
        out.generation=command.generation;
        const bool kindOk=command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Cancel||command.kind==PhraseCommandKind::Audition;
        const bool needsPlan=command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Audition;
        if(command.generation==0||!kindOk||(needsPlan&&(!command.phrase.valid()||command.phrase.generation!=command.generation||!command.plan.valid()||command.plan.generation!=command.generation))){
            out.status=PhraseSubmitStatus::Rejected;
            return out;
        }
        const auto prior=pending_.load(std::memory_order_acquire);
        const auto applied=applied_.load(std::memory_order_acquire);
        if(command.generation<=prior){
            out.status=PhraseSubmitStatus::Rejected;
            return out;
        }
        slots_[back_]=command;
        back_=middle_.exchange(back_|dirty,std::memory_order_acq_rel)&3u;
        pending_.store(command.generation,std::memory_order_release);
        if(prior>applied){
            out.status=PhraseSubmitStatus::Superseded;
            out.supersededGeneration=prior;
        }else{
            out.status=command.kind==PhraseCommandKind::Cancel?PhraseSubmitStatus::Cancelled:PhraseSubmitStatus::Accepted;
        }
        return out;
    }
    bool consume(ArticulationCommand& command) noexcept {
        if(!(middle_.load(std::memory_order_acquire)&dirty)) return false;
        front_=middle_.exchange(front_,std::memory_order_acq_rel)&3u;
        command=slots_[front_];
        return true;
    }
    void mark_applied(std::uint32_t generation) noexcept {applied_.store(generation,std::memory_order_release);}
};

} // namespace mhac::tts
