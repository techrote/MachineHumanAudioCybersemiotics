#include "host_bridge.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <memory>
#include <new>
using namespace mhac::tts::aperture_engine;
#ifdef _WIN32
#define EXPORT extern "C" __declspec(dllexport)
#else
#define EXPORT extern "C" __attribute__((visibility("default")))
#endif
// Single owner, stopped construction/destruction; no thread or audio-device I/O.
// Flat command arrays avoid foreign compiler struct-layout dependencies.
namespace {
constexpr unsigned block=512, limit=128;
struct Instrument {
    HostBridge h;
    std::array<float,block> l{},r{};
    std::array<Event,limit> events{};
};
}
EXPORT void* mhac_open(unsigned rate) noexcept {
    auto p=std::unique_ptr<Instrument>(new(std::nothrow) Instrument{});
    if(!p || !p->h.prepare(rate,block))return nullptr;
    return p.release();
}
EXPORT void mhac_close(void* p) noexcept {delete static_cast<Instrument*>(p);}
// Commands are five int32 values: kind (0 off, 1 on, 2 pressure, 3 all off),
// channel, MIDI pitch, velocity/pressure [0,127], sample offset. No mutation
// on malformed commands. Host note identity is channel + pitch, as in MIDI1.
EXPORT int mhac_render(void* p,float* out,unsigned frames,const std::int32_t* cmd,unsigned count,
                       double colour,double opening) noexcept {
    if(!p||!out||!frames||frames>block||count>limit||(count&&!cmd)||
       !valid_targets({colour,opening}))return 0;
    auto& s=*static_cast<Instrument*>(p);
    for(unsigned i=0;i<count;++i){
        const auto* c=cmd+5*i;
        if(c[0]<0||c[0]>3||c[4]<0||static_cast<unsigned>(c[4])>=frames ||
           (i&&c[4]<cmd[5*(i-1)+4]))return 0;
        if(c[0]==3){s.events[i]={static_cast<unsigned>(c[4]),EventKind::AllOff};continue;}
        if(c[3]<0||c[3]>127)return 0;
        const auto k=c[0]==0?EventKind::Off:c[0]==1?EventKind::On:EventKind::Pressure;
        if(!translate_note(s.events[i],static_cast<unsigned>(c[4]),k,-1,c[1],c[2],c[3]/127.0))return 0;
    }
    Point a{0,colour},b{0,opening};
    if(!s.h.process(s.l.data(),s.r.data(),frames,{&a,1},{&b,1},{s.events.data(),count}))return 0;
    for(unsigned i=0;i<frames;++i){out[2*i]=std::isfinite(s.l[i])?std::clamp(s.l[i]*2.f,-.35f,.35f):0.f;
        out[2*i+1]=std::isfinite(s.r[i])?std::clamp(s.r[i]*2.f,-.35f,.35f):0.f;}
    return 1;
}
