#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

#if defined(__FAST_MATH__) || (defined(__FINITE_MATH_ONLY__) && __FINITE_MATH_ONLY__ > 0) || defined(_M_FP_FAST)
#error "Foundry runtime controls require finite-aware floating-point semantics"
#endif

namespace mhac::tts::foundry3 {
// Audio-owned transient state; no persistence or host-visible parameters.
class MasterGainRamp {
    double current_=0, target_=0, step_=0;
    std::uint32_t remaining_=0, length_=240;
    bool primed_=false;
public:
    // Caller has validated sampleRate in [8000,192000] and target in [0,1].
    void configure(double sampleRate) noexcept {
        length_=static_cast<std::uint32_t>(std::ceil(sampleRate*.005));
        reset();
    }
    void reset() noexcept { primed_=false; remaining_=0; step_=0; }
    double tick(double target) noexcept {
        if(!primed_) {
            current_=target_=target; remaining_=0; step_=0; primed_=true;
            return current_;
        }
        if(target!=target_) {
            target_=target;
            remaining_=length_;
            step_=(target_-current_)/static_cast<double>(remaining_);
        }
        if(remaining_) {
            if(--remaining_==0) current_=target_;
            else {
                const auto next=current_+step_;
                current_=std::clamp(next,std::min(current_,target_),std::max(current_,target_));
            }
        }
        return current_;
    }
};

// A host supplies endpoint tempo, not necessarily the intra-block tempo map.
// Only flag a musical seek outside the entire supported 30..480 BPM envelope.
// Re-anchor after invalid/unsynced contexts or a changed endpoint tempo.
class MusicContinuity {
    double previous_=0, expected_=0, tempo_=0, rate_=0;
    std::int32_t frames_=0;
    bool valid_=false;
    static bool valid_input(double ppq,double tempo,double rate) noexcept {
        return std::isfinite(ppq)&&std::isfinite(tempo)&&tempo>=30&&tempo<=480&&
            std::isfinite(rate)&&rate>=8000&&rate<=192000&&std::isfinite(ppq*rate*.5);
    }
public:
    void reset() noexcept { valid_=false; }
    bool jump(bool enabled,double ppq,double tempo,double rate) const noexcept {
        if(!enabled||!valid_||tempo!=tempo_||rate!=rate_||!valid_input(ppq,tempo,rate))return false;
        const double scale=std::max({1.0,std::abs(expected_),std::abs(ppq)});
        const double tolerance=std::max(2*tempo/(60*rate),8*std::numeric_limits<double>::epsilon()*scale);
        const double advance=ppq-previous_;
        const double low=frames_*30.0/(60*rate), high=frames_*480.0/(60*rate);
        return std::abs(ppq-expected_)>tolerance&&(advance<low-tolerance||advance>high+tolerance);
    }
    void observe(bool enabled,double ppq,double tempo,double rate,std::int32_t frames) noexcept {
        reset();
        if(!enabled||frames<=0||!valid_input(ppq,tempo,rate))return;
        const double next=ppq+frames*tempo/(60*rate);
        if(!std::isfinite(next))return;
        previous_=ppq;expected_=next;tempo_=tempo;rate_=rate;frames_=frames;valid_=true;
    }
};
} // namespace mhac::tts::foundry3
