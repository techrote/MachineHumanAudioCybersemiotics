#pragma once
#include "note_tuning.hpp"
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace mhac::tts::foundry3 {
// Host pressure with a concrete note ID uses the existing channel/ID identity.
// Without an ID, address all host voices of this channel/pitch, never audition.
inline bool pressure_matches(Identity request,Identity voice) noexcept {
    return request.valid()&&!request.internal&&!voice.internal&&
        request.channel==voice.channel&&
        (request.id>=0?request.id==voice.id:request.pitch==voice.pitch);
}
// Pressure raises the original velocity towards unity, never above it.
// No pressure retains the original gain exactly. The ramp is audio-owned and
// transient; note creation/stealing/reset discard all prior pressure.
class VoicePressure {
    double current_=0,target_=0,step_=0;
    std::uint32_t remaining_=0,length_=240;
public:
    // Called with an already validated engine sample rate.
    void configure(double rate) noexcept {
        current_=target_=step_=0;remaining_=0;
        length_=static_cast<std::uint32_t>(std::ceil(rate*.005));
    }
    bool set(double pressure) noexcept {
        if(!std::isfinite(pressure)||pressure<0||pressure>1)return false;
        if(pressure==target_)return true;
        target_=pressure;remaining_=length_;
        step_=(target_-current_)/static_cast<double>(remaining_);
        return true;
    }
    double tick(double velocity) noexcept {
        if(remaining_) {
            if(--remaining_==0)current_=target_;
            else current_=std::clamp(current_+step_,std::min(current_,target_),std::max(current_,target_));
        }
        if(current_==0)return velocity;
        return std::clamp(velocity+current_*(1-velocity),velocity,1.);
    }
};
} // namespace mhac::tts::foundry3
