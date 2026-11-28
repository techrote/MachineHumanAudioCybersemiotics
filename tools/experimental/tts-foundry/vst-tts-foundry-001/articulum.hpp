#pragma once
#include "logos.hpp"
#include "articulation.hpp"
#include <array>
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace mhac::tts {

struct ArticulumParameters {
    float tongueFront = .5f;
    float tongueHeight = .5f;
    float lipRound = .25f;
    float aspiration = .08f;
    float nasal = .05f;
    float pitchSemitones = 0.f;
    float gain = .8f;
};

class Articulum {
    static constexpr std::size_t N=24;
    static constexpr double internalRate_=48000.0;
    static constexpr double releaseSeconds_=0.035;
    static constexpr double decaySeconds_=0.120;
    double sr_=48000.0;
    std::array<double,N> right_{};
    std::array<double,N> left_{};
    std::array<double,N> area_{};
    std::array<double,N> target_{};
    std::uint32_t noise_=0x9e3779b9u;
    double phase_=0.0,note_=60.0,velocity_=0.0,level_=0.0,nasalState_=0.0;
    double releaseStep_=0.0,resamplePhase_=0.0,previousOut_=0.0,currentOut_=0.0,impulse_=0.0;
    double previousClosure_=0.0;
    std::uint32_t tailRemaining_=0;
    bool gate_=false,resamplePrimed_=false;
    ArticulumParameters p_{};
    ArticulationPlan articulation_{};
    std::size_t articulationIndex_=0;
    std::uint64_t articulationSample_=0;
    bool articulationActive_=false;

    double noise() noexcept {
        noise_^=noise_<<13;noise_^=noise_>>17;noise_^=noise_<<5;
        return (double(noise_)/double(0xffffffffu))*2.0-1.0;
    }
    static std::uint32_t internal_samples(double seconds) noexcept {return static_cast<std::uint32_t>(std::ceil(seconds*internalRate_));}
    void clear_waveguide() noexcept {right_.fill(0.0);left_.fill(0.0);nasalState_=0.0;previousOut_=0.0;currentOut_=0.0;}
    ArticulationFrame manual_frame() const noexcept {
        ArticulationFrame f{};f.tongueFront=p_.tongueFront;f.tongueHeight=p_.tongueHeight;f.lipRound=p_.lipRound;f.aspiration=p_.aspiration;f.nasal=p_.nasal;f.voicing=1.f;f.effort=1.f;f.pitchCents=0;f.durationMs=100;return f;
    }
    ArticulationFrame current_articulation() noexcept {
        if(!articulationActive_||!articulation_.count)return manual_frame();
        const auto index=std::min(articulationIndex_,std::size_t(articulation_.count-1));const auto next=std::min(index+1,std::size_t(articulation_.count-1));const auto duration=std::max<std::uint64_t>(1,std::uint64_t(articulation_.frames[index].durationMs)*std::uint64_t(internalRate_)/1000u);const double t=std::min(1.0,double(articulationSample_)/double(duration));
        auto frame=interpolate_articulation(articulation_.frames[index],articulation_.frames[next],t);
        ++articulationSample_;
        if(articulationSample_>=duration){articulationSample_=0;if(articulationIndex_+1<articulation_.count)++articulationIndex_;else if(articulation_.mode==PhrasePlaybackMode::Loop)articulationIndex_=0;else{articulationActive_=false;note_off();}}
        return frame;
    }
    void update_target(const ArticulationFrame& frame) noexcept {
        for(std::size_t i=0;i<N;++i)target_[i]=1.0;
        const double center=5.0+double(frame.tongueFront)*(double(N)-10.0);const double depth=0.78*double(frame.tongueHeight);
        for(std::size_t i=0;i<N;++i){const double d=(double(i)-center)/3.5;target_[i]=std::max(.16,1.0-depth*std::exp(-0.5*d*d));}
        const double lip=std::clamp(double(frame.lipRound),0.0,1.0);target_[N-1]=std::max(.12,1.0-.72*lip);target_[N-2]=std::max(.16,1.0-.48*lip);target_[N-3]=std::max(.20,1.0-.28*lip);target_[2]*=1.15;target_[3]*=1.10;
        if(frame.closure>0){const auto idx=std::min<std::size_t>(N-4,std::max<std::size_t>(2,std::size_t(std::lround(center))));target_[idx]=std::max(.025,target_[idx]*(1.0-.96*double(frame.closure)));}
    }
    double internal_tick() noexcept {
        if(!gate_&&level_<=0.0&&tailRemaining_==0&&impulse_==0.0)return 0.0;
        if(!gate_&&level_>0.0)level_=std::max(0.0,level_-releaseStep_);
        if(!gate_&&tailRemaining_>0){--tailRemaining_;if(tailRemaining_==0){level_=0.0;impulse_=0.0;clear_waveguide();return 0.0;}}
        const auto frame=current_articulation();update_target(frame);
        if(previousClosure_>.75&&frame.closure<.30)impulse_=std::max(impulse_,.38*level_);
        previousClosure_=frame.closure;
        const double f0=midi_hz(note_+double(p_.pitchSemitones)+double(frame.pitchCents)/100.0);phase_+=f0/internalRate_;phase_-=std::floor(phase_);
        const double open=phase_<0.62?std::sin(3.14159265358979323846*phase_/0.62):0.0;const double glottal=(open*open*2.0-0.65)*level_*double(frame.voicing)*double(frame.effort);const double injected=impulse_;impulse_=0.0;const double excitation=glottal+noise()*double(frame.aspiration)*0.22*level_*double(frame.effort)+injected;
        for(std::size_t i=0;i<N;++i)area_[i]+=0.0015*(target_[i]-area_[i]);
        std::array<double,N> nr{};std::array<double,N> nl{};nr[0]=0.985*(excitation+0.55*left_[0]);
        for(std::size_t i=0;i+1<N;++i){const double denom=area_[i]+area_[i+1];const double k=std::clamp((area_[i]-area_[i+1])/std::max(1e-9,denom),-.82,.82);const double ri=right_[i],li=left_[i+1];nr[i+1]=0.997*((1.0+k)*ri-k*li);nl[i]=0.997*(k*ri+(1.0-k)*li);}
        if(frame.fricative>0){const auto idx=std::min<std::size_t>(N-3,std::max<std::size_t>(2,std::size_t(std::lround(4.0+double(frame.tongueFront)*double(N-8)))));nr[idx]+=noise()*double(frame.fricative)*.16*level_*double(frame.effort);}
        nl[N-1]=-0.78*right_[N-1];const double lip=right_[N-1]*0.42;right_=nr;left_=nl;nasalState_=0.94*nasalState_+0.06*(right_[7]-left_[7]);const double y=(lip*(1.0-double(frame.nasal))+nasalState_*double(frame.nasal)*0.38)*double(p_.gain);return clamp1(y);
    }
public:
    static constexpr double internal_rate() noexcept{return internalRate_;}static constexpr double release_seconds() noexcept{return releaseSeconds_;}static constexpr double decay_seconds() noexcept{return decaySeconds_;}static constexpr double tail_seconds() noexcept{return releaseSeconds_+decaySeconds_;}
    bool prepare(double sr) noexcept {if(!valid_rate(sr))return false;sr_=sr;reset();for(auto& a:area_)a=1.0;update_target(manual_frame());return true;}
    void reset() noexcept {clear_waveguide();phase_=0;velocity_=0;level_=0;gate_=false;tailRemaining_=0;releaseStep_=0;resamplePhase_=0;resamplePrimed_=false;impulse_=0;previousClosure_=0;articulationIndex_=0;articulationSample_=0;}
    void set_parameters(ArticulumParameters p) noexcept {p.tongueFront=finite_clampf(p.tongueFront,0.f,1.f,p_.tongueFront);p.tongueHeight=finite_clampf(p.tongueHeight,0.f,1.f,p_.tongueHeight);p.lipRound=finite_clampf(p.lipRound,0.f,1.f,p_.lipRound);p.aspiration=finite_clampf(p.aspiration,0.f,1.f,p_.aspiration);p.nasal=finite_clampf(p.nasal,0.f,1.f,p_.nasal);p.pitchSemitones=finite_clampf(p.pitchSemitones,-24.f,24.f,p_.pitchSemitones);p.gain=finite_clampf(p.gain,0.f,1.f,p_.gain);p_=p;if(!articulationActive_)update_target(manual_frame());}
    ArticulumParameters parameters() const noexcept{return p_;}
    bool set_articulation_plan(const ArticulationPlan& plan) noexcept {if(!plan.valid())return false;articulation_=plan;articulationIndex_=0;articulationSample_=0;articulationActive_=true;previousClosure_=0;return true;}
    void clear_articulation_plan() noexcept {articulationActive_=false;articulationIndex_=0;articulationSample_=0;previousClosure_=0;update_target(manual_frame());}
    bool articulation_plan_active() const noexcept{return articulationActive_;}
    void note_on(double midi,double velocity,bool retrigger=true) noexcept {note_=finite_clamp(midi,0.0,127.0,note_);velocity_=finite_clamp(velocity,0.0,1.0,0.0);gate_=velocity_>0;level_=velocity_;tailRemaining_=0;releaseStep_=0;if(gate_&&retrigger&&articulationActive_){articulationIndex_=0;articulationSample_=0;previousClosure_=0;}}
    void note_off() noexcept {if(!gate_&&level_<=0.0)return;gate_=false;const auto release=std::max<std::uint32_t>(1,internal_samples(releaseSeconds_));releaseStep_=level_/double(release);tailRemaining_=internal_samples(tail_seconds());}
    bool active() const noexcept{return gate_||level_>0.0||tailRemaining_>0;}void begin_block() noexcept {}
    std::uint32_t latency_samples() const noexcept{return static_cast<std::uint32_t>(std::ceil(sr_/internalRate_));}std::uint32_t tail_samples() const noexcept{return static_cast<std::uint32_t>(std::ceil(sr_*tail_seconds()))+latency_samples();}
    void inject_impulse(double amplitude=1.0) noexcept {impulse_=finite_clamp(amplitude,-1.0,1.0,0.0);tailRemaining_=std::max(tailRemaining_,internal_samples(decaySeconds_));}
    double tick() noexcept {resamplePhase_+=internalRate_/sr_;while(resamplePhase_>=1.0){previousOut_=currentOut_;currentOut_=internal_tick();resamplePhase_-=1.0;resamplePrimed_=true;}if(!resamplePrimed_)return 0.0;return clamp1(previousOut_+(currentOut_-previousOut_)*resamplePhase_);}
};

} // namespace mhac::tts
