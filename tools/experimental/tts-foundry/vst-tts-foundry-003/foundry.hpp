#pragma once
// Native experimental foundation. Host/editor and wire transport are separate gates.
#include "../vst-tts-foundry-001/phrase_authoring.hpp"
#include "note_tuning.hpp"
#include "voice_pressure.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <limits>
#include <memory>
#include <new>
#include <string_view>

namespace mhac::tts::foundry3 {
constexpr double tau=6.2831853071795864769;
constexpr unsigned capacity=8;
inline bool rate_ok(double r) noexcept { return std::isfinite(r)&&r>=8000&&r<=192000; }
inline bool in(double x,double a,double b) noexcept { return std::isfinite(x)&&x>=a&&x<=b; }
inline double hz(double n) noexcept { return 440*std::exp2((n-69)/12); }
inline double noise(std::uint32_t& s) noexcept {
    s^=s<<13; s^=s>>17; s^=s<<5;
    return double(s)/2147483647.5-1;
}
struct Stereo { double l=0,r=0; };
// A bounded acoustic residue only: no note ID, event ID, plan pointer or
// timeline. Repeated retirement captures the last emitted composite sample,
// rather than accumulating tails or restarting an old utterance.
constexpr double declickSeconds=.004;
struct Declick {
    Stereo last{},from{};
    std::uint32_t remaining=0,length=0;
    bool active() const noexcept { return remaining!=0; }
    void retire(double sr) noexcept {
        from=last;
        length=static_cast<std::uint32_t>(std::ceil(sr*declickSeconds));
        remaining=(from.l!=0||from.r!=0)?length:0;
    }
    Stereo mix(Stereo dry) noexcept {
        if(remaining) {
            const double t=double(remaining)/length;
            const double g=t*t*(3-2*t);
            // Convex crossfade: repeated retirement cannot accumulate amplitude.
            dry.l=dry.l*(1-g)+from.l*g;dry.r=dry.r*(1-g)+from.r*g;
            --remaining;
        }
        last=dry;
        return dry;
    }
};
inline double blend(double a,double b,double t) noexcept {return a+(b-a)*t;}
inline double transition(double frame,double duration,double sr,double speed) noexcept {
    const double span=std::min(duration*.2,sr*declickSeconds*speed);
    const double t=std::clamp(1-(duration-frame)/span,0.0,1.0);
    return t*t*(3-2*t);
}
inline double harmonic_weight(double frequency,double sr) noexcept {
    return std::clamp((sr*.45-frequency)/(sr*.05),0.0,1.0);
}
enum class Excitation : std::uint8_t { Harmonic, Breath, Hybrid };
struct Patch {
    double pitch=0,pan=0,gain=.65,character=1,rate=1;
    Excitation excitation=Excitation::Hybrid;
    bool valid() const noexcept {
        return in(pitch,-24,24)&&in(pan,-1,1)&&in(gain,0,1)&&in(character,.5,2)&&in(rate,.25,4)
            &&static_cast<unsigned>(excitation)<=2;
    }
};
struct Lane {
    PhraseDocument phrase{};
    Patch patch{};
    double delayMs=0;
};
struct Score {
    std::uint32_t generation=1;
    std::array<Lane,capacity> lanes{};
    unsigned count=0;
};
struct Coeff { double c=0,s=0,g=0; };
inline Coeff coeff(double f,double bw,double sr) noexcept {
    const double r=std::exp(-3.141592653589793*bw/sr);
    const double w=tau*std::min(f,sr*.42)/sr;
    return {r*std::cos(w),r*std::sin(w),1-r};
}
struct Unit {
    std::uint32_t frames=1;
    double ratio=1,voiced=0,hiss=0,gain=0;
    std::array<Coeff,3> resonators{};
    std::array<double,3> frequencies{};
};
struct CompiledLane {
    std::array<Unit,96> units{};
    unsigned count=0;
    std::uint32_t delay=0;
    bool loop=false;
    double pitch=0,left=0,right=0,character=1;
    Excitation excitation=Excitation::Hybrid;
};
// The historical SEMANTIC VOICES dialogue uses reciprocal multiplication.
// POLYPHONEME retains the precise division path and existing authored output.
template<bool HistoricalSemantic=false>
inline bool compile_lane(const Lane& lane,double sr,CompiledLane& result) noexcept {
    const auto& d=lane.phrase;
    if(!rate_ok(sr)||!d.valid()||d.truncated||d.unsupported||!lane.patch.valid()||
       !in(lane.delayMs,0,60000)) return false;
    CompiledLane out{};
    out.count=d.count;
    out.delay=static_cast<std::uint32_t>(std::llround(lane.delayMs*sr/1000));
    out.loop=d.mode==PhrasePlaybackMode::Loop;
    out.pitch=lane.patch.pitch;
    out.character=lane.patch.character;
    out.excitation=lane.patch.excitation;
    // Constant-power stereo position, with headroom reserved in the mixer.
    const double pan=(lane.patch.pan+1)*tau/8;
    out.left=lane.patch.gain*std::cos(pan);
    out.right=lane.patch.gain*std::sin(pan);
    for(unsigned i=0;i<out.count;++i) {
        if(static_cast<unsigned>(d.phones[i])>static_cast<unsigned>(Phone::Ng)) return false;
        const auto p=spec(d.phones[i]);
        const auto q=d.performance[i];
        Unit u{};
        u.frames=static_cast<std::uint32_t>(std::max(1.0,std::round(q.durationMs*sr/1000/lane.patch.rate)));
        if constexpr(HistoricalSemantic) u.ratio=std::exp2(q.pitchCents*0x1.b4e81b4e81b4fp-11);
        else u.ratio=std::exp2(q.pitchCents/1200.0);
        u.voiced=p.voiced;
        u.hiss=p.noise;
        u.gain=std::min(1.0,double(p.gain)*(1+.005*q.stress));
        u.frequencies={p.f1*lane.patch.character,p.f2*lane.patch.character,p.f3*lane.patch.character};
        for(unsigned j=0;j<3;++j) u.resonators[j]=coeff(u.frequencies[j],100+100*j,sr);
        out.units[i]=u;
    }
    result=out;
    return true;
}
// Locate an authored offset in compiled reference-rate frames. No rendering,
// allocation, or iteration proportional to the seek distance.
inline bool locate_lane(const CompiledLane& lane,double elapsed,unsigned& phone,double& frame,double& delay) noexcept {
    if(!std::isfinite(elapsed)||elapsed<0||!lane.count)return false;
    phone=0;frame=0;delay=0;
    if(elapsed<lane.delay){delay=lane.delay-elapsed;return true;}
    elapsed-=lane.delay;
    double total=0;
    for(unsigned i=0;i<lane.count;++i)total+=lane.units[i].frames;
    if(lane.loop)elapsed=std::fmod(elapsed,total);
    else if(elapsed>=total)return false;
    for(unsigned i=0;i<lane.count;++i) {
        if(elapsed<lane.units[i].frames){phone=i;frame=elapsed;return true;}
        elapsed-=lane.units[i].frames;
    }
    return false;
}
struct CompiledScore {
    std::uint32_t generation=0;
    unsigned count=0;
    double sampleRate=0;
    std::array<CompiledLane,capacity> lanes{};
};
inline bool compile_score(const Score& score,double sr,CompiledScore& result) noexcept {
    if(!score.generation||score.count==0||score.count>capacity||!rate_ok(sr)) return false;
    CompiledScore out{};
    out.generation=score.generation;
    out.count=score.count;
    out.sampleRate=sr;
    for(unsigned i=0;i<out.count;++i) if(!compile_lane(score.lanes[i],sr,out.lanes[i])) return false;
    result=out;
    return true;
}
struct ComplexMode {
    double x=0,y=0;
    double tick(double excitation,const Coeff& c) noexcept {
        const double a=c.c*x-c.s*y+c.g*excitation;
        y=c.s*x+c.c*y; x=a;
        return x;
    }
};
// Runtime slots own identity, timeline, oscillator/filter state, and release.
// Prepared score is copied only on stopped-host adoption; no per-sample planning.
struct Voice {
    bool active=false,releasing=false;
    Identity identity{};
    unsigned lane=0,phone=0;
    double frame=0,delay=0;
    std::uint32_t release=0,seed=1;
    std::uint64_t serial=0;
    double phase=0,baseHz=0,velocity=0,age=0;
    VoicePressure pressure{};
    std::array<ComplexMode,3> modes{};
};
class Polyphoneme {
    CompiledScore score_{};
    std::array<Voice,capacity> voices_{};
    std::array<Declick,capacity> residues_{};
    std::uint64_t serial_=0,steals_=0;
    double sr_=48000,speed_=1;
    std::uint32_t tail_=960;
    unsigned steal_slot() const noexcept {
        unsigned best=0;
        for(unsigned i=1;i<capacity;++i) {
            if(voices_[i].releasing!=voices_[best].releasing) {
                if(voices_[i].releasing) best=i;
            } else if(voices_[i].serial<voices_[best].serial) best=i;
        }
        return best;
    }
    double sample(Voice& v) noexcept {
        if(!v.active) return 0;
        if(v.releasing&&v.release==0) { v=Voice{}; return 0; }
        double releaseGain=1;
        if(v.releasing) {
            releaseGain=double(v.release)/tail_;
            --v.release;
        }
        const double velocity=v.pressure.tick(v.velocity);
        if(v.delay>0) {
            v.delay-=speed_;
            if(v.delay<0){v.frame=-v.delay;v.delay=0;}
            return 0;
        }
        const auto& l=score_.lanes[v.lane];
        const auto& u=l.units[v.phone];
        const auto next=v.phone+1<l.count?v.phone+1:(l.loop?0:v.phone);
        const auto& following=l.units[next];
        const double glide=transition(v.frame,u.frames,sr_,speed_);
        const double ratio=blend(u.ratio,following.ratio,glide);
        const double f=std::min(v.baseHz*ratio,sr_*.42);
        v.phase+=f/sr_;
        if(v.phase>=1) v.phase-=1;
        const double angle=tau*v.phase;
        double harmonic=std::sin(angle);
        harmonic+=.45*harmonic_weight(f*2,sr_)*std::sin(2*angle);
        harmonic+=.2*harmonic_weight(f*3,sr_)*std::sin(3*angle);
        harmonic/=1.65;
        const double voiced=l.excitation==Excitation::Breath?0:blend(u.voiced,following.voiced,glide);
        const double h=blend(u.hiss,following.hiss,glide);
        const double hiss=l.excitation==Excitation::Breath?std::max(.6,h):
                          l.excitation==Excitation::Harmonic?h*.15:h;
        const double e=harmonic*voiced+noise(v.seed)*hiss*.6;
        double resonance=0;
        constexpr std::array<double,3> weights{{.55,.3,.15}};
        for(unsigned i=0;i<3;++i) {
            const auto& a=u.resonators[i];const auto& b=following.resonators[i];
            // Convex pole interpolation stays within the unit disk.
            const Coeff c{blend(a.c,b.c,glide),blend(a.s,b.s,glide),blend(a.g,b.g,glide)};
            resonance+=weights[i]*v.modes[i].tick(e,c);
        }
        const double attack=std::min(1.0,v.age/(sr_*.004+1));
        const bool final=v.phone+1==l.count&&(!l.loop||v.releasing);
        const double end=final?std::min(1.0,(u.frames-v.frame)/(speed_*(sr_*.006+1))):1;
        const double y=(.24*e+.76*resonance)*blend(u.gain,following.gain,glide)*attack*end*velocity*releaseGain;
        v.age+=1;v.frame+=speed_;
        if(v.frame>=u.frames) {
            v.frame-=u.frames;
            if(++v.phone>=l.count) {
                if(l.loop&&!v.releasing) v.phone=0;
                else v=Voice{};
            }
        }
        return y;
    }
public:
    // Stopped lifecycle only. Accepted scores are produced by compile_score.
    bool adopt_stopped(const Score& s,double sr) noexcept {
        CompiledScore prepared{};
        if(!compile_score(s,sr,prepared)||s.generation<=score_.generation) return false;
        replace_prepared(prepared);
        return true;
    }
    // Accept only a plan constructed by compile_score and held by a safe publisher.
    // Bounded copy, no allocation or compilation on the audio thread.
    void replace_prepared(const CompiledScore& prepared) noexcept {
        reset();score_=prepared;sr_=prepared.sampleRate;
        tail_=static_cast<std::uint32_t>(std::ceil(sr_*.02));
    }
    bool set_tempo(double bpm,bool sync) noexcept {
        if(sync&&!in(bpm,30,480))return false;
        speed_=sync?bpm/120:1;return true;
    }
    void reset() noexcept { voices_={};residues_={};serial_=0;steals_=0; }
    std::uint32_t generation() const noexcept { return score_.generation; }
    unsigned lane_count() const noexcept { return score_.count; }
    std::uint64_t steals() const noexcept { return steals_; }
    unsigned active() const noexcept {
        unsigned n=0; for(const auto& v:voices_) if(v.active) ++n; return n;
    }
    bool owns(Identity key) const noexcept {
        for(const auto& v:voices_) if(v.active&&!v.releasing&&same(key,v.identity)) return true;
        return false;
    }
    bool note_off(Identity key) noexcept {
        if(!key.valid()) return false;
        Voice* selected=nullptr;
        for(auto& v:voices_) if(v.active&&!v.releasing&&same(key,v.identity)&&
           (!selected||v.serial<selected->serial)) selected=&v;
        if(!selected) return false;
        selected->releasing=true; selected->release=tail_; return true;
    }
    bool note_on(Identity key,unsigned lane,double velocity,double elapsed=0,double tuningCents=0) noexcept {
        if(!key.valid()||lane>=score_.count||!in(velocity,0,1)||!std::isfinite(tuningCents)) return false;
        if(velocity==0) return note_off(key);
        if(serial_==std::numeric_limits<std::uint64_t>::max()) return false;
        Voice v{};
        if(!locate_lane(score_.lanes[lane],elapsed,v.phone,v.frame,v.delay))return false;
        unsigned slot=capacity;
        if(key.id>=0) for(unsigned i=0;i<capacity;++i)
            if(voices_[i].active&&same(key,voices_[i].identity)) {slot=i;break;}
        if(slot==capacity) for(unsigned i=0;i<capacity;++i)
            if(!voices_[i].active) {slot=i;break;}
        if(slot==capacity) { slot=steal_slot(); ++steals_; }
        if(voices_[slot].active||residues_[slot].active())residues_[slot].retire(sr_);
        v.active=true;v.identity=key;v.lane=lane;v.serial=++serial_;
        v.seed=static_cast<std::uint32_t>(v.serial)*2654435761u;
        if(!v.seed) v.seed=1;
        v.velocity=velocity;
        v.pressure.configure(sr_);
        v.baseHz=hz(key.pitch+score_.lanes[lane].pitch+note_tuning_semitones(tuningCents));
        voices_[slot]=v;return true;
    }
    unsigned note_pressure(Identity key,double pressure) noexcept {
        if(!key.valid()||key.internal||!in(pressure,0,1))return 0;
        unsigned count=0;
        for(auto& v:voices_)if(v.active&&!v.releasing&&pressure_matches(key,v.identity)) {
            if(v.pressure.set(pressure))++count;
        }
        return count;
    }
    void all_notes_off() noexcept {
        for(auto& v:voices_) if(v.active&&!v.releasing) {v.releasing=true;v.release=tail_;}
    }
    Stereo tick() noexcept {
        Stereo out{};
        for(unsigned i=0;i<capacity;++i) {
            auto& v=voices_[i];Stereo dry{};
            if(v.active) {
                const auto& lane=score_.lanes[v.lane];
                const double y=sample(v)/capacity;
                dry={lane.left*y,lane.right*y};
            }
            const auto mixed=residues_[i].mix(dry);
            out.l+=mixed.l;out.r+=mixed.r;
        }
        return out;
    }
};

// Context semantics are explicit authored data, not inferred from sound.
enum class Knowledge : std::uint8_t { Asserted, Unknown, Uncertain };
enum class Intent : std::uint8_t { Statement, Revision, Acknowledge, Disagree, Interrupt };
enum class Style : std::uint8_t { Spoken, Melodic, Breathy, Rhythmic, Abstract, Cue };
enum class Decision : std::uint8_t { Accepted, Rejected, Unresolved, Supersedes };
constexpr unsigned eventCapacity=32,roleCapacity=4;
struct Role {
    Patch patch{};
    Style style=Style::Spoken;
    std::uint8_t note=60;
};
struct Event {
    std::uint32_t id=0,target=0,atMs=0;
    unsigned source=0;
    Intent intent=Intent::Statement;
    Knowledge knowledge=Knowledge::Unknown;
    // Optional manually authored/lexically overridden phrase, including edited phones.
    bool overridePhrase=false;
    PhraseDocument phrase{};
};
struct Rules {
    std::array<PhraseDocument,3> statement{};
    std::array<PhraseDocument,4> relation{};
};
inline Rules default_rules() noexcept {
    return {{{make_phrase_document("the lamp is blue"),make_phrase_document("state unknown"),
              make_phrase_document("perhaps the lamp is blue")}},
            {{make_phrase_document("correction amber"),make_phrase_document("received"),
              make_phrase_document("i disagree"),make_phrase_document("wait")}}};
}
struct Scenario {
    std::uint32_t generation=1;
    std::array<Role,roleCapacity> roles{};
    std::array<Event,eventCapacity> events{};
    Rules rules=default_rules();
    unsigned roleCount=0,count=0;
};
struct Receipt {
    std::uint32_t id=0,target=0;
    Decision decision=Decision::Rejected;
    // Rule indices 0..2 statements, 3..6 relation, 7 override.
    unsigned rule=0;
};
struct Utterance {
    std::uint32_t id=0,target=0,frame=0;
    unsigned source=0;
    bool cancelTarget=false;
    Style style=Style::Spoken;
    double pitchHz=0;
    CompiledLane lane{};
};
struct Dialogue {
    std::uint32_t generation=0;
    unsigned count=0,receiptCount=0;
    double sampleRate=0;
    std::array<Utterance,eventCapacity> utterances{};
    std::array<Receipt,eventCapacity> receipts{};
};
// Compiler runs off audio thread. Events are ordered by authored time; ties use
// authored order. Rejected and unresolved items never emit audio. Revision and
// interrupt cancel future output of an already accepted target, never history.
inline bool compile_dialogue(const Scenario& scenario,double sr,Dialogue& result) noexcept {
    if(!rate_ok(sr)||!scenario.generation||scenario.roleCount==0||scenario.roleCount>roleCapacity||
       scenario.count>eventCapacity) return false;
    for(unsigned i=0;i<scenario.roleCount;++i) {
        const auto& r=scenario.roles[i];
        if(!r.patch.valid()||r.note>127||static_cast<unsigned>(r.style)>5) return false;
    }
    // Large plan scratch lives off the limited Windows thread stack.
    std::unique_ptr<Dialogue> scratch(new(std::nothrow) Dialogue{});
    if(!scratch) return false;
    auto& out=*scratch;
    out.generation=scenario.generation;out.sampleRate=sr;out.receiptCount=scenario.count;
    std::array<bool,eventCapacity> superseded{};
    for(unsigned i=0;i<scenario.count;++i) {
        const auto& e=scenario.events[i];
        auto& receipt=out.receipts[i];
        receipt.id=e.id;receipt.target=e.target;
        if(i&&e.atMs<scenario.events[i-1].atMs) return false;
        if(!e.id||e.atMs>60000||e.source>=scenario.roleCount||
           static_cast<unsigned>(e.intent)>4||static_cast<unsigned>(e.knowledge)>2) continue;
        bool duplicate=false;
        for(unsigned k=0;k<i;++k) if(scenario.events[k].id==e.id) duplicate=true;
        if(duplicate) continue;
        unsigned target=eventCapacity;
        if(e.intent==Intent::Statement) {
            if(e.target) continue;
        } else {
            for(unsigned k=0;k<i;++k)
                if(scenario.events[k].id==e.target&&
                   (out.receipts[k].decision==Decision::Accepted||
                    out.receipts[k].decision==Decision::Supersedes)&&!superseded[k]) {target=k;break;}
            if(target==eventCapacity) {receipt.decision=Decision::Unresolved;continue;}
            if(e.intent==Intent::Revision&&scenario.events[target].source!=e.source) continue;
        }
        const auto& role=scenario.roles[e.source];
        Lane lane{};
        lane.patch=role.patch;
        if(e.overridePhrase) {lane.phrase=e.phrase;receipt.rule=7;}
        else if(e.intent==Intent::Statement) {
            receipt.rule=static_cast<unsigned>(e.knowledge);
            lane.phrase=scenario.rules.statement[receipt.rule];
        } else {
            receipt.rule=2+static_cast<unsigned>(e.intent);
            lane.phrase=scenario.rules.relation[static_cast<unsigned>(e.intent)-1];
            // A non-asserted revision must not silently emit the asserted default correction.
            if(e.intent==Intent::Revision&&e.knowledge!=Knowledge::Asserted) {
                receipt.rule=static_cast<unsigned>(e.knowledge);
                lane.phrase=scenario.rules.statement[receipt.rule];
            }
        }
        lane.phrase.mode=PhrasePlaybackMode::OneShot;
        Utterance u{};
        if(!compile_lane<true>(lane,sr,u.lane)) continue;
        u.id=e.id;u.target=e.target;u.source=e.source;u.style=role.style;
        u.pitchHz=440*std::exp2((role.note+role.patch.pitch-69)*0x1.5555555555555p-4);
        u.frame=static_cast<std::uint32_t>(std::llround(e.atMs*sr/1000));
        u.cancelTarget=e.intent==Intent::Revision||e.intent==Intent::Interrupt;
        if(u.cancelTarget) {
            superseded[target]=true;
            receipt.decision=Decision::Supersedes;
        } else receipt.decision=Decision::Accepted;
        out.utterances[out.count++]=u;
    }
    result=out;
    return true;
}
struct Speaking {
    bool active=false;
    unsigned index=0,phone=0;
    std::uint32_t seed=1;
    double frame=0,phase=0,age=0,rhythmPhase=0;
    std::array<double,3> modalPhase{};
};
// Different realization from POLYPHONEME: voiced amplitude-gated spectral
// carriers, not a filtered common excitation. No anatomical or semantic claim.
class SemanticVoices {
    Dialogue plan_{};
    std::array<Speaking,roleCapacity> roles_{};
    std::array<Declick,roleCapacity> residues_{};
    double clock_=0,speed_=1,transpose_=1;
    unsigned next_=0;
    bool playing_=false;
    static double wrap(double x) noexcept { return x-std::floor(x); }
    double render(Speaking& v) noexcept {
        const auto& utterance=plan_.utterances[v.index];
        const auto& u=utterance.lane.units[v.phone];
        const auto sr=plan_.sampleRate;
        // Explicit historical evaluation order, proved by #863 native replay.
        const double invFrames=1.0/u.frames;
        const double invSr=1.0/sr;
        const double progress=v.frame*invFrames;
        const auto style=utterance.style;
        const bool final=v.phone+1==utterance.lane.count;
        const auto next=final?v.phone:v.phone+1;
        const auto& following=utterance.lane.units[next];
        const double glide=final?0:transition(v.frame,u.frames,sr,speed_);
        const auto contour=[style](unsigned phone,double p) noexcept {
            return style==Style::Melodic?(phone%4)*.09:style==Style::Abstract?.3*p:.035*p;
        };
        const double trajectory=blend(contour(v.phone,progress),contour(next,0),glide);
        const double pitch=std::min((utterance.pitchHz*blend(u.ratio,following.ratio,glide))*((1+trajectory)*transpose_),sr*.35);
        const double rhythm=style==Style::Rhythmic?std::min((3*speed_)*invFrames,.05):0;
        v.phase=wrap(v.phase+pitch*invSr);
        v.rhythmPhase=wrap(v.rhythmPhase+rhythm);
        // Reserve the amplitude-modulation sideband bandwidth. This is
        // not a claim of ideal bandlimiting for time-varying trajectories.
        const double carrierLimit=sr*.45-pitch-rhythm*sr;
        double spectral=0;
        constexpr std::array<double,3> weights{{.6,.27,.13}};
        for(unsigned i=0;i<3;++i) {
            const double frequency=std::min(blend(u.frequencies[i],following.frequencies[i],glide)*(1+trajectory),carrierLimit);
            v.modalPhase[i]=wrap(v.modalPhase[i]+frequency*invSr);
            spectral+=weights[i]*std::sin(tau*v.modalPhase[i]);
        }
        double gate=.5+.5*std::cos(tau*v.phase);
        if(style==Style::Rhythmic) gate*=.5+.5*std::cos(tau*v.rhythmPhase);
        const double aspiration=noise(v.seed);
        const double voice=blend(u.voiced,following.voiced,glide);
        const double gain=blend(u.gain,following.gain,glide);
        const double voiced=style==Style::Breathy?voice*.15:voice;
        double y=spectral*gate*voiced+.35*aspiration*std::max(blend(u.hiss,following.hiss,glide),style==Style::Breathy?.7:0.);
        if(style==Style::Cue) y=std::sin(tau*v.phase)*gain;
        const double end=final?std::min(1.0,(u.frames-v.frame)/(speed_*(sr*.006+1))):1;
        y*=gain*std::min(1.0,v.age/(sr*.004+1))*end;
        v.age+=1;v.frame+=speed_;
        if(v.frame>=u.frames) {
            v.frame-=u.frames;
            if(++v.phone>=utterance.lane.count) v=Speaking{};
        }
        return y;
    }
    void retire_role(unsigned i) noexcept {
        if(roles_[i].active||residues_[i].active())residues_[i].retire(plan_.sampleRate);
        roles_[i]=Speaking{};
    }
    // Due events are always applied in compiled authored order, even if the
    // seek skips their whole acoustic extent. Residues are never event owners.
    void due(bool reconstruct) noexcept {
        while(next_<plan_.count&&plan_.utterances[next_].frame<=clock_) {
            const auto& u=plan_.utterances[next_];
            if(u.cancelTarget)for(unsigned i=0;i<roleCapacity;++i)
                if(roles_[i].active&&plan_.utterances[roles_[i].index].id==u.target)retire_role(i);
            retire_role(u.source);
            Speaking v{};v.index=next_;v.seed=u.id*2654435761u;
            if(!v.seed)v.seed=1;
            double delay=0;
            v.active=locate_lane(u.lane,clock_-u.frame,v.phone,v.frame,delay);
            // Semantic lanes have no authored lane delay. Reconstructed
            // acoustic state deliberately starts fresh, without history.
            roles_[u.source]=v;
            ++next_;
        }
        if(reconstruct)residues_={}; // no synthetic past acoustic samples
    }
public:
    bool adopt_stopped(const Scenario& s,double sr) noexcept {
        if(s.generation<=plan_.generation) return false;
        std::unique_ptr<Dialogue> d(new(std::nothrow) Dialogue{});
        if(!d||!compile_dialogue(s,sr,*d)) return false;
        replace_prepared(*d);return true;
    }
    // Compiled plans are immutable; this bounded copy is an adoption, not planning.
    void replace_prepared(const Dialogue& prepared) noexcept {cancel();plan_=prepared;}
    bool set_tempo(double bpm,bool sync) noexcept {
        if(sync&&!in(bpm,30,480))return false;
        speed_=sync?bpm/120:1;return true;
    }
    bool set_transpose(double semitones) noexcept {
        if(!in(semitones,-48,48))return false;
        transpose_=std::exp2(semitones*0x1.5555555555555p-4);return true;
    }
    const Dialogue& compiled() const noexcept { return plan_; }
    // Hard cancel is reserved for authored-plan adoption and lifecycle reset.
    void cancel() noexcept { roles_={};residues_={};playing_=false;clock_=0;next_=0; }
    // Musical release revokes all timeline authority immediately.
    void release() noexcept {
        for(unsigned i=0;i<roleCapacity;++i)retire_role(i);
        playing_=false;clock_=0;next_=0;
    }
    void play() noexcept { release();playing_=true; }
    void play_at(double elapsed) noexcept {
        cancel();
        if(!std::isfinite(elapsed)||elapsed<0)return;
        clock_=elapsed;playing_=true;due(true);
    }
    bool owns_event(std::uint32_t id) const noexcept {
        for(const auto& v:roles_)if(v.active&&plan_.utterances[v.index].id==id)return true;
        return false;
    }
    bool active() const noexcept {
        if(playing_)return true;
        for(const auto& r:residues_)if(r.active())return true;
        return false;
    }
    Stereo tick() noexcept {
        Stereo out{};
        if(playing_)due(false);
        bool any=false;
        for(unsigned i=0;i<roleCapacity;++i) {
            auto& v=roles_[i];Stereo dry{};
            if(v.active) {
                const auto& lane=plan_.utterances[v.index].lane;
                const double y=render(v)/roleCapacity;
                dry={lane.left*y,lane.right*y};any=any||v.active;
            }
            const auto mixed=residues_[i].mix(dry);
            out.l+=mixed.l;out.r+=mixed.r;
        }
        if(playing_) {
            clock_+=speed_;
            if(!any&&next_==plan_.count)playing_=false;
        }
        return out;
    }
};
} // namespace mhac::tts::foundry3
