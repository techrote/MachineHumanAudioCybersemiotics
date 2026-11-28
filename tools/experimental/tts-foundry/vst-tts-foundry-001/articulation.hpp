#pragma once
#include "phrase_authoring.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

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

} // namespace mhac::tts
