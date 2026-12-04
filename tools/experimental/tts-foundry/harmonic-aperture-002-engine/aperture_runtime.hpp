#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>

namespace mhac::tts::aperture_engine {
// Audio-owned control, one shared ramp per frame, independent of voice count.
// Coefficients are interpolated, not the opening angle itself. A new command
// starts from the currently audible coefficients, not the previous target.
class Aperture {
    static constexpr double tau=6.28318530717958647692;
    using Coefficients=std::array<double,24>;
    static Coefficients coefficients(double opening) noexcept {
        Coefficients out{};
        const double q=.2+.6*opening;
        const double s=std::sin(tau*.5*q),c=std::cos(tau*.5*q);
        double sq=s,cq=c;
        for(unsigned k=1;k<=out.size();++k){
            out[k-1]=sq/double(k);
            const double next=sq*c+cq*s;
            cq=cq*c-sq*s;sq=next;
        }
        return out;
    }
    Coefficients current_=coefficients(.5),from_=current_,target_=current_;
    double colour_=0,fromColour_=0,targetColour_=0,targetOpening_=.5;
    std::uint32_t remaining_=0,length_=480;
public:
    void reset(double rate) noexcept {
        *this=Aperture{};
        length_=static_cast<std::uint32_t>(std::ceil(rate*.010));
    }
    bool set(double colour,double opening) noexcept {
        if(!std::isfinite(colour)||colour<0||colour>1||!std::isfinite(opening)||opening<0||opening>1)return false;
        if(colour==targetColour_&&opening==targetOpening_)return true;
        from_=current_;fromColour_=colour_;
        if(opening!=targetOpening_)target_=coefficients(opening);
        targetOpening_=opening;targetColour_=colour;remaining_=length_;
        return true;
    }
    void advance() noexcept {
        if(!remaining_)return;
        if(--remaining_==0){current_=target_;colour_=targetColour_;return;}
        const double t=1-double(remaining_)/length_;
        colour_=fromColour_+(targetColour_-fromColour_)*t;
        for(unsigned k=0;k<current_.size();++k)current_[k]=from_[k]+(target_[k]-from_[k])*t;
    }
    double colour()const noexcept{return colour_;}
    double rich(double phase,double f,double sr) const noexcept {
        // Internal valid phase/frequency/rate supplied by the actual engine.
        const double a=tau*phase,s=std::sin(a),c=std::cos(a);
        double sa=s,ca=c,sum=0,norm=0;
        const double df=f/sr;
        for(unsigned k=1;k<=current_.size();++k){
            const double ratio=k*df;
            if(ratio>=.45)break;
            const double w=ratio<=.40?1:(.45-ratio)*20;
            const double b=w*current_[k-1];
            sum+=b*sa;norm+=std::abs(b);
            const double next=sa*c+ca*s;
            ca=ca*c-sa*s;sa=next;
        }
        return norm>0?std::clamp(sum/norm,-1.,1.):0;
    }
};
}
