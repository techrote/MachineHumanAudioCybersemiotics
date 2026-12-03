#pragma once
#include "insert.hpp"
namespace mhac::headroom {
// Fixed policy chosen by type, not an automatable mode. No change to donor IDs.
inline std::array<float,2> linkedKnee(double l,double r,double engagement=1.) noexcept {
    const double knee=1.-.25*engagement, span=.23*engagement;
    const double p=std::max(std::abs(l),std::abs(r));
    if(p<=knee) return {float(l),float(r)};
    const double d=p-knee, g=(knee+span*d/(span+d))/p;
    return {float(l*g),float(r*g)};
}
template<class Core,bool Guard=true> class Insert {
    Core core_{};
    std::uint32_t fade_=0,position_=0;
    double gain_=1.,amount_=0.,alpha_=0.;
    static double valid(double x,double lo,double hi,double fallback) noexcept {
        return std::isfinite(x)?std::clamp(x,lo,hi):fallback;
    }
public:
    bool prepare(double rate) noexcept {
        if(!core_.prepare(rate)) {fade_=0;return false;}
        fade_=static_cast<std::uint32_t>(std::ceil(.012*rate));
        alpha_=-std::expm1(-1/(.012*rate)); reset();return true;
    }
    void reset() noexcept {
        position_=0;gain_=1.;amount_=0.;
        for(auto& ch:core_.bank)for(auto& voice:ch)for(auto& r:voice)r.x=r.y=0.;
        core_.mix=.5;core_.wet=1.;
    }
    std::array<float,2> tick(std::array<float,2> in,InsertControls c) noexcept {
        if(!fade_||(!c.enabled&&position_==0))return in;
        if(c.enabled&&position_<fade_)++position_;
        if(!c.enabled&&position_>0)--position_;
        if(position_==0){reset();return in;}
        gain_+=alpha_*(valid(c.wetGain,1.,4.,gain_)-gain_);
        amount_+=alpha_*(valid(c.wet,0.,1.,amount_)-amount_);
        const auto y=core_.tick(in[0],in[1],c.morph,1.);
        const double w=amount_*double(position_)/double(fade_);
        std::array<double,2> z{};
        for(unsigned ch=0;ch<2;++ch){
            const double dry=valid(in[ch],-1.,1.,0.);
            z[ch]=dry+w*(gain_*double(y[ch])-dry);
        }
        if constexpr(Guard){
            // Fade the protection itself with engagement; do not introduce a
            // step at bypass for valid full-scale dry input.
            return linkedKnee(z[0],z[1],double(position_)/double(fade_));
        }else return {float(std::clamp(z[0],-1.,1.)),float(std::clamp(z[1],-1.,1.))};
    }
    bool bypassed() const noexcept{return position_==0;}
};
}
