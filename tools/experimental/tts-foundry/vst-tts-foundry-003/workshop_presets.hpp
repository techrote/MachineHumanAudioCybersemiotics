#pragma once
#include "foundry.hpp"
#include "workshop_pan.hpp"

// Workshop 004: authored musical scores, independent of runtime and wire format.
namespace mhac::tts::foundry3 {
inline constexpr std::array<const char*,4> workshopPolyNames{{
    "paper-canon","hinge-hocket","tidal-ostinato","breath-lattice"}};
inline constexpr std::array<const char*,4> workshopSemanticNames{{
    "two-lanterns","unsent-atlas","glass-door","tide-of-clocks"}};

inline Score workshop_poly(unsigned n) {
    Score s{};s.count=capacity;
    const std::array<std::array<const char*,8>,4> phrases{{
        {{"fold the light","fold the light","fold the light","fold the light",
          "turn the page","turn the page","turn the page","turn the page"}},
        {{"ka","ta","sha","ru","ma","na","ho","a"}},
        {{"the tide","comes in","the tide","goes out","under","over","under","over"}},
        {{"a shi","ho a","sha ru","i ho","u ma","e na","ah ha","a ru"}}
    }};
    n=std::min(n,3u);
    for(unsigned i=0;i<s.count;++i) {
        auto& l=s.lanes[i];
        l.phrase=make_phrase_document(phrases[n][i],1,n>=2?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
        l.patch.pan=workshopPolyPan[i];
        l.patch.gain=n==3?.55:.72;
        l.patch.character=.65+.15*double(i);
        l.patch.excitation=n==3?Excitation::Breath:Excitation::Hybrid;
        if(n==0) {l.delayMs=360.*i;l.patch.pitch=double(i%4)*3-5;}
        if(n==1) {l.delayMs=240.*i;l.patch.pitch=double(i%4)*5-7;}
        if(n==2) {l.delayMs=110.*i;l.patch.rate=.8+.12*double(i%4);l.patch.pitch=double(i%4)*4-6;}
        if(n==3) {l.delayMs=175.*i;l.patch.rate=.55+.17*i;l.patch.pitch=double(i)-4;}
        for(unsigned j=0;j<l.phrase.count;++j) {
            auto& perf=l.phrase.performance[j];
            if(n==1)perf.durationMs=static_cast<std::uint16_t>(j%2==0?85:110);
            if(n==2)perf.durationMs=static_cast<std::uint16_t>(j%3==0?210:125);
            if(n==3)perf.durationMs=static_cast<std::uint16_t>(180+35*((i+j)%5));
            perf.stress=static_cast<std::int8_t>(j%3==0?35:-10);
            perf.pitchCents=static_cast<std::int16_t>(n==3?0:100*(int((i+j)%5)-2));
        }
    }
    return s;
}
inline Scenario workshop_semantic(unsigned n) {
    Scenario s{};s.roleCount=roleCapacity;
    n=std::min(n,3u);
    for(unsigned i=0;i<s.roleCount;++i) {
        auto& r=s.roles[i];
        r.patch.pan=workshopSemanticPan[i];
        r.patch.character=.7+.28*i;
        r.patch.rate=.85+.12*i;
        r.patch.gain=.7;
        r.note=static_cast<std::uint8_t>(55+5*i);
        r.style=static_cast<Style>(i);
    }
    const auto add=[&](std::uint32_t id,std::uint32_t target,std::uint32_t ms,unsigned src,
                       Intent kind,Knowledge knowledge,const char* phrase) {
        auto& e=s.events[s.count++];
        e.id=id;e.target=target;e.atMs=ms;e.source=src;e.intent=kind;e.knowledge=knowledge;
        e.overridePhrase=true;e.phrase=make_phrase_document(phrase);
    };
    using I=Intent;using K=Knowledge;
    if(n==0) {
        add(1,0,0,0,I::Statement,K::Asserted,"the paper lamp is blue");
        add(2,1,1000,1,I::Disagree,K::Uncertain,"i see a gold light");
        add(3,1,2200,0,I::Revision,K::Asserted,"the paper lamp is gold");
        add(4,3,3500,2,I::Acknowledge,K::Asserted,"a gold light");
        add(5,0,4700,3,I::Statement,K::Uncertain,"a shadow may be blue");
    } else if(n==1) {
        s.roles[2].style=Style::Abstract;s.roles[3].style=Style::Cue;
        add(1,0,0,0,I::Statement,K::Unknown,"the map has no name");
        add(2,99,650,1,I::Acknowledge,K::Unknown,"a missing page"); // intentionally unresolved
        add(3,0,1400,1,I::Statement,K::Uncertain,"perhaps a river");
        add(4,3,1850,3,I::Interrupt,K::Unknown,"wait");
        add(5,0,2800,2,I::Statement,K::Unknown,"no shore no name");
        add(6,5,4200,0,I::Acknowledge,K::Asserted,"i hear the blank");
    } else if(n==2) {
        // Same fictional content, deliberately distinct acoustic roles.
        add(1,0,0,0,I::Statement,K::Asserted,"a door of glass");
        add(2,1,1200,1,I::Acknowledge,K::Asserted,"a door of glass");
        add(3,0,2500,2,I::Statement,K::Asserted,"a door of glass");
        add(4,3,3700,3,I::Acknowledge,K::Asserted,"a door of glass");
        add(5,0,5000,1,I::Statement,K::Asserted,"glass becomes song");
    } else {
        s.roles[0].style=Style::Rhythmic;s.roles[1].style=Style::Melodic;
        s.roles[2].style=Style::Cue;s.roles[3].style=Style::Abstract;
        add(1,0,0,0,I::Statement,K::Asserted,"tick tock the clock");
        add(2,0,480,1,I::Statement,K::Uncertain,"a tide of time");
        add(3,1,960,1,I::Revision,K::Asserted,"wrong source"); // intentionally rejected
        add(4,2,1440,2,I::Interrupt,K::Asserted,"stop");
        add(5,1,2200,0,I::Revision,K::Asserted,"the clock is a drum");
        add(6,5,3200,3,I::Acknowledge,K::Asserted,"drum drum");
        add(7,0,4600,1,I::Statement,K::Uncertain,"time returns");
    }
    return s;
}
} // namespace mhac::tts::foundry3
