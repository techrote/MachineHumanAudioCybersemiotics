#pragma once
#include <algorithm>
#include <cmath>

namespace mhac::tts::excitation_lab {
constexpr double tau=6.28318530717958647692;
constexpr unsigned maxHarmonics=24;
inline double taper(double f,double sr) noexcept {
    return std::clamp((sr*.45-f)/(sr*.05),0.0,1.0);
}
// Formula from pinned POLYPHONEME foundry.hpp, lines 57-59, 228-232.
inline double legacy(double angle,double f,double sr) noexcept {
    double h=std::sin(angle);
    h+=.45*taper(f*2,sr)*std::sin(2*angle);
    h+=.2*taper(f*3,sr)*std::sin(3*angle);
    return h/1.65;
}
// Caller owns phase and smoothing. Opening and colour are normalized controls.
// Zero colour preserves the legacy expression; no parameter or state IDs added.
inline double voiced(double phase,double f,double sr,double colour,double opening) noexcept {
    if(!std::isfinite(phase)||phase<0||phase>=1||!std::isfinite(sr)||sr<16000||sr>192000||
       !std::isfinite(f)||f<=0||f>sr*.42||!std::isfinite(colour)||!std::isfinite(opening))return 0;
    const double a=tau*phase;
    const double old=legacy(a,f,sr);
    colour=std::clamp(colour,0.,1.);
    if(colour==0)return old;
    const double q=.2+.6*std::clamp(opening,0.,1.);
    const double s=std::sin(a),c=std::cos(a),u=std::sin(tau*.5*q),v=std::cos(tau*.5*q);
    double sa=s,ca=c,sq=u,cq=v,sum=0,norm=0;
    for(unsigned k=1;k<=maxHarmonics;++k){
        const double w=taper(k*f,sr);
        if(w==0)break;
        const double n=double(k);
        const double b=w*sq/n; // zero-mean pulse-family Fourier coefficients
        sum+=b*sa;norm+=std::abs(b);
        const double nextS=sa*c+ca*s,nextQ=sq*v+cq*u;
        ca=ca*c-sa*s;sa=nextS;cq=cq*v-sq*u;sq=nextQ;
    }
    const double rich=norm>0?std::clamp(sum/norm,-1.,1.):0;
    return (1-colour)*old+colour*rich;
}
}
