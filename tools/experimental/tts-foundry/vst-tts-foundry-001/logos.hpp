#pragma once
#include "fixed_queue.hpp"
#include "phrase_authoring.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace mhac::tts {

constexpr double kTau = 6.283185307179586476925286766559;
inline bool valid_rate(double sr) noexcept { return std::isfinite(sr) && sr >= 8000.0 && sr <= 384000.0; }
inline double finite_clamp(double x,double lo,double hi,double fallback) noexcept { return std::isfinite(x)?std::clamp(x,lo,hi):fallback; }
inline float finite_clampf(float x,float lo,float hi,float fallback) noexcept { return std::isfinite(x)?std::clamp(x,lo,hi):fallback; }
inline double midi_hz(double note) noexcept { return 440.0 * std::pow(2.0, (finite_clamp(note,0.0,127.0,69.0) - 69.0) / 12.0); }
inline double clamp1(double x) noexcept { return std::max(-1.0, std::min(1.0, std::isfinite(x)?x:0.0)); }

struct LogosParameters {
    float pitchSemitones = 0.f;
    float rate = 1.f;
    float whisper = 0.f;
    float formantShiftSemitones = 0.f;
    float articulation = .65f;
    float gain = .75f;
};

inline PhraseDocument document_from_plan(const PhrasePlan& plan,std::uint32_t generation=1) noexcept {
    PhraseDocument d{};d.generation=generation?generation:1;d.count=plan.count;d.unsupported=plan.unsupported;d.truncated=plan.truncated;d.text[0]='\0';d.textBytes=0;
    for(std::size_t i=0;i<plan.count;++i){d.phones[i]=plan.phones[i];d.performance[i].durationMs=static_cast<std::uint16_t>(std::lround(std::clamp(double(spec(plan.phones[i]).duration),.01,4.0)*1000.0));}
    return d;
}

class Logos {
    double sr_ = 48000.0;
    PhraseDocument document_ = make_program_document(0);
    SpscQueue<PhraseDocument,4> pending_{};
    std::uint32_t noise_ = 0x12345678u;
    std::size_t phone_ = 0;
    std::uint64_t inPhone_ = 0;
    double phase_ = 0.0;
    double note_ = 60.0;
    double velocity_ = 0.0;
    bool gate_ = false;
    bool phraseEnded_ = false;
    LogosParameters p_{};

    double noise() noexcept {
        noise_ ^= noise_ << 13; noise_ ^= noise_ >> 17; noise_ ^= noise_ << 5;
        return (double(noise_) / double(0xffffffffu)) * 2.0 - 1.0;
    }
    static double gaussian(double x, double mu, double width) noexcept {
        const double d=(x-mu)/width; return std::exp(-0.5*d*d);
    }
public:
    bool prepare(double sr) noexcept { if(!valid_rate(sr)) return false; sr_=sr; reset(); return true; }
    void reset() noexcept { phone_=0; inPhone_=0; phase_=0; velocity_=0; gate_=false;phraseEnded_=false; }
    void set_parameters(LogosParameters p) noexcept {
        p.pitchSemitones=finite_clampf(p.pitchSemitones,-24.f,24.f,p_.pitchSemitones);
        p.rate=finite_clampf(p.rate,.35f,3.f,p_.rate);
        p.whisper=finite_clampf(p.whisper,0.f,1.f,p_.whisper);
        p.formantShiftSemitones=finite_clampf(p.formantShiftSemitones,-18.f,18.f,p_.formantShiftSemitones);
        p.articulation=finite_clampf(p.articulation,0.f,1.f,p_.articulation);
        p.gain=finite_clampf(p.gain,0.f,1.f,p_.gain);
        p_=p;
    }
    LogosParameters parameters() const noexcept { return p_; }
    const PhraseDocument& document() const noexcept { return document_; }
    void set_document(const PhraseDocument& d) noexcept { if(d.valid()){document_=d;phone_=0;inPhone_=0;phraseEnded_=false;} }
    void set_plan(PhrasePlan p) noexcept { if(p.valid())set_document(document_from_plan(p,document_.generation+1)); }
    bool enqueue_document(const PhraseDocument& d) noexcept { return d.valid()&&pending_.push(d); }
    bool enqueue_plan(const PhrasePlan& p) noexcept { return p.valid()&&enqueue_document(document_from_plan(p,document_.generation+1)); }
    void begin_block() noexcept { PhraseDocument p{},latest{};bool have=false;while(pending_.pop(p)){latest=p;have=true;}if(have)set_document(latest); }
    void note_on(double midi, double velocity, bool retrigger=true) noexcept {
        note_=finite_clamp(midi,0.0,127.0,note_);velocity_=finite_clamp(velocity,0.0,1.0,0.0);gate_=velocity_>0;
        if(gate_&&retrigger){phone_=0;inPhone_=0;phraseEnded_=false;}
    }
    void note_off() noexcept { gate_=false; velocity_=0.0; }
    bool active() const noexcept { return gate_ && velocity_>0.0&&!phraseEnded_; }
    void cancel_phrase() noexcept { phraseEnded_=true;phone_=0;inPhone_=0; }

    double tick() noexcept {
        if (!active() || !document_.count) return 0.0;
        const auto a = spec(document_.phones[phone_]);
        const auto nextIndex = (phone_ + 1 < document_.count) ? phone_+1 : phone_;
        const auto b = spec(document_.phones[nextIndex]);
        const auto& pa=document_.performance[phone_];const auto& pb=document_.performance[nextIndex];
        const double dur = std::max(1.0, (double(pa.durationMs)/1000.0) * sr_ / double(p_.rate));
        const double u = std::min(1.0, double(inPhone_) / dur);
        const double transitionStart = 0.72 + 0.22*(1.0-double(p_.articulation));
        const double blend = u <= transitionStart ? 0.0 : std::min(1.0,(u-transitionStart)/(1.0-transitionStart));
        const auto lerp=[&](double x,double y){return x+(y-x)*blend;};
        const double shift = std::pow(2.0,double(p_.formantShiftSemitones)/12.0);
        const double f1=lerp(a.f1,b.f1)*shift, f2=lerp(a.f2,b.f2)*shift, f3=lerp(a.f3,b.f3)*shift;
        const double voiced=lerp(a.voiced,b.voiced)*(1.0-double(p_.whisper));
        const double hiss=std::max(lerp(a.noise,b.noise),double(p_.whisper)*0.65);
        const double stress=std::clamp(1.0+0.006*lerp(pa.stress,pb.stress),.25,1.75);
        const double gain=lerp(a.gain,b.gain)*double(p_.gain)*velocity_*stress;
        const double phrasePitch=lerp(pa.pitchCents,pb.pitchCents)/100.0;
        const double f0=midi_hz(note_+double(p_.pitchSemitones)+phrasePitch);
        phase_ += f0/sr_; phase_ -= std::floor(phase_);
        double harmonic=0.0, norm=0.0;
        const unsigned maxH=24;
        for(unsigned h=1;h<=maxH;++h){
            const double fh=f0*double(h); if(fh>0.46*sr_) break;
            const double env=0.15 + 1.35*gaussian(fh,f1,120.0) + 1.0*gaussian(fh,f2,180.0) + .7*gaussian(fh,f3,240.0);
            const double amp=env/double(h);
            harmonic += amp*std::sin(kTau*phase_*double(h)); norm += amp;
        }
        if(norm>0.0) harmonic/=norm;
        const double onset=std::min(1.0,double(inPhone_)/(0.006*sr_+1.0));
        const double end=std::min(1.0,std::max(0.0,(dur-double(inPhone_))/(0.008*sr_+1.0)));
        const double y=(harmonic*voiced + noise()*hiss*0.28)*gain*onset*end;
        ++inPhone_;
        if(double(inPhone_)>=dur){
            inPhone_=0;
            if(phone_+1<document_.count) ++phone_;
            else if(document_.mode==PhrasePlaybackMode::Loop)phone_=0;
            else {phone_=0;phraseEnded_=true;}
        }
        return clamp1(y);
    }
};

} // namespace mhac::tts
