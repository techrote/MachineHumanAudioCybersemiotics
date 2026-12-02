#pragma once
#include <array>
#include <cmath>

namespace mhac::tts::foundry3 {
// Authored grid, not a live DAW tempo follower. All changes transactional.
inline bool canon_delays(unsigned count,unsigned mask,double bpm,unsigned grid,
                         int start,int stride,std::array<double,8>& delays) noexcept {
    if(count==0||count>8||mask==0||mask>=(1u<<count)||!std::isfinite(bpm)||
       bpm<20||bpm>400||grid<1||grid>32||start<0||start>12800||stride< -12800||stride>12800)return false;
    auto next=delays;
    int rank=0;
    for(unsigned i=0;i<count;++i)if(mask&(1u<<i)) {
        const int tick=start+rank++*stride;
        const double ms=60000.0*double(tick)/(bpm*double(grid));
        if(ms<0||ms>60000)return false;
        next[i]=ms;
    }
    delays=next;
    return true;
}
inline bool lane_shape(unsigned count,unsigned mask,double gain0,double gain1,double pan0,double pan1,
                       std::array<double,8>& gains,std::array<double,8>& pans) noexcept {
    const auto valid=[](double x,double lo,double hi){return std::isfinite(x)&&x>=lo&&x<=hi;};
    if(count==0||count>8||mask==0||mask>=(1u<<count)||!valid(gain0,0,1)||!valid(gain1,0,1)||
       !valid(pan0,-1,1)||!valid(pan1,-1,1))return false;
    unsigned selected=0;
    for(unsigned i=0;i<count;++i)if(mask&(1u<<i))++selected;
    unsigned rank=0;
    for(unsigned i=0;i<count;++i)if(mask&(1u<<i)) {
        const double t=selected>1?double(rank)/double(selected-1):0;
        gains[i]=(1-t)*gain0+t*gain1;
        pans[i]=(1-t)*pan0+t*pan1;
        ++rank;
    }
    return true;
}
}
