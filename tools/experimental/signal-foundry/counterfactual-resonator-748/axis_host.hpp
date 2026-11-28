#pragma once
#include "axis_memory.hpp"
#include <atomic>
#include <mutex>

namespace mhac::counterfactual::axis {
constexpr unsigned firstID=2100;
enum Parameter : unsigned { MidHz, SideHz, MidGain, SideGain, MidMonitor, SideMonitor, MidPeak, SidePeak, Wet, Bypass, EraseMid, EraseSide, Count };
struct Config {
    Controls mid{220,1000,500,1,false,false,1000}, side{330,1000,500,1,false,false,1000};
    unsigned wet=700; bool bypass=false;
};
inline bool axisValid(Controls c) noexcept {return valid(c)&&c.wet==1000&&!c.erase&&!c.bypass&&(c.peakMix==0||c.peakMix==1000);}
inline bool validConfig(Config c) noexcept {return axisValid(c.mid)&&axisValid(c.side)&&c.wet<=1000;}
// 26 bits per axis, ten wet bits, one bypass bit. Bit 63 is reserved.
inline std::uint64_t packAxis(Controls c) noexcept {return std::uint64_t(c.hz)|(std::uint64_t(c.gain)<<13)|(std::uint64_t(c.monitor)<<23)|(std::uint64_t(c.peakMix!=0)<<25);}
inline Controls unpackAxis(std::uint64_t w) noexcept {return {std::uint16_t(w&8191),1000,std::uint16_t((w>>13)&1023),std::uint8_t((w>>23)&3),false,false,std::uint16_t((w&(1ull<<25))?1000:0)};}
inline std::uint64_t pack(Config c) noexcept {return packAxis(c.mid)|(packAxis(c.side)<<26)|(std::uint64_t(c.wet)<<52)|(std::uint64_t(c.bypass)<<62);}
inline Config unpack(std::uint64_t w) noexcept {return {unpackAxis(w),unpackAxis(w>>26),unsigned((w>>52)&1023),bool((w>>62)&1)};}
using State=std::array<std::uint8_t,12>;
inline State encode(Config c) noexcept {State s{'A','X','0','1'};auto w=pack(c);for(unsigned i=0;i<8;++i)s[4+i]=std::uint8_t(w>>(8*i));return s;}
inline bool decode(const State& s,Config& c) noexcept {if(s[0]!='A'||s[1]!='X'||s[2]!='0'||s[3]!='1'||(s[11]&128))return false;std::uint64_t w=0;for(unsigned i=0;i<8;++i)w|=std::uint64_t(s[4+i])<<(8*i);auto n=unpack(w);if(!validConfig(n))return false;c=n;return true;}
inline double normalized(Config c,unsigned id) noexcept {
    switch(id){case MidHz:return (c.mid.hz-40)/5960.0;case SideHz:return (c.side.hz-40)/5960.0;case MidGain:return c.mid.gain/1000.0;case SideGain:return c.side.gain/1000.0;case MidMonitor:return c.mid.monitor/2.0;case SideMonitor:return c.side.monitor/2.0;case MidPeak:return c.mid.peakMix/1000.0;case SidePeak:return c.side.peakMix/1000.0;case Wet:return c.wet/1000.0;case Bypass:return c.bypass?1:0;default:return 0;}
}
inline bool change(Config& c,unsigned id,double v) noexcept {
    if(!std::isfinite(v))return false;
    v=std::clamp(v,0.0,1.0);
    switch(id){case MidHz:c.mid.hz=std::uint16_t(40+std::lround(v*5960));break;case SideHz:c.side.hz=std::uint16_t(40+std::lround(v*5960));break;case MidGain:c.mid.gain=std::uint16_t(std::lround(v*1000));break;case SideGain:c.side.gain=std::uint16_t(std::lround(v*1000));break;case MidMonitor:c.mid.monitor=std::uint8_t(std::lround(v*2));break;case SideMonitor:c.side.monitor=std::uint8_t(std::lround(v*2));break;case MidPeak:c.mid.peakMix=v>=.5?1000:0;break;case SidePeak:c.side.peakMix=v>=.5?1000:0;break;case Wet:c.wet=unsigned(std::lround(v*1000));break;case Bypass:c.bypass=v>=.5;break;default:return false;}return true;
}
static_assert(std::atomic<std::uint64_t>::is_always_lock_free,"requires lock-free configuration mailbox");
class Host {
    AxisMemory dsp_{};Config current_{};bool midHigh_=false,sideHigh_=false;
    // Only state callers take this mutex; the audio owner never does.
    mutable std::mutex stateMutex_;
    std::atomic<std::uint64_t> requested_{pack(Config{})},published_{pack(Config{})};
    std::atomic<std::uint64_t> sequence_{0},completed_{0};
    std::uint64_t admitted_=0; // audio owner only; even request sequence
    void apply() noexcept {dsp_.configure(current_.mid,current_.side,current_.bypass?0:current_.wet);}
public:
    bool prepare(double rate) noexcept {if(!validSampleRate(rate))return false;begin();apply();const bool ok=dsp_.prepare(rate);midHigh_=sideHigh_=false;end();return ok;}
    void reset() noexcept {begin();apply();dsp_.reset();midHigh_=sideHigh_=false;end();}
    bool request(const State& s) noexcept {
        Config c;if(!decode(s,c))return false;
        const std::lock_guard<std::mutex> lock(stateMutex_);
        const auto seq=sequence_.load();
        if(seq>std::numeric_limits<std::uint64_t>::max()-2)return false;
        sequence_.store(seq+1); // odd: request publication in progress
        requested_.store(pack(c));
        sequence_.store(seq+2); // even: complete request, even for identical bytes
        return true;
    }
    State save() const noexcept {
        const std::lock_guard<std::mutex> lock(stateMutex_);
        const auto seq=sequence_.load();
        // Do not expose an older completed block after accepting a restore.
        const auto w=completed_.load()==seq?published_.load():requested_.load();
        return encode(unpack(w));
    }
    void begin() noexcept {
        // Bounded, sequentially consistent snapshot; defer a racing request.
        const auto seq=sequence_.load();
        if((seq&1)||seq==admitted_)return;
        const auto w=requested_.load();
        if(sequence_.load()!=seq)return;
        admitted_=seq;current_=unpack(w);apply();midHigh_=sideHigh_=false;
    }
    void end() noexcept {
        published_.store(pack(current_));
        completed_.store(admitted_);
    }
    bool parameter(unsigned id,double v) noexcept {if(!std::isfinite(v))return false;if(id==EraseMid||id==EraseSide){auto& high=id==EraseMid?midHigh_:sideHigh_;const bool next=v>=.5;if(next&&!high){if(id==EraseMid)dsp_.eraseMid();else dsp_.eraseSide();}high=next;return true;}if(!change(current_,id,v))return false;apply();return true;}
    template<class T> void frame(T& l,T& r) noexcept {auto x=dsp_.process(l,r);l=static_cast<T>(x.left);r=static_cast<T>(x.right);}
};
}
