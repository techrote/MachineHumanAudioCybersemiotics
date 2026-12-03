#pragma once
#include "aperture_polyphoneme.hpp"
#include <cstdint>

namespace mhac::tts::aperture_engine {
// Audio-owned targets. Separate lanes are merged at the same sample offset,
// last point wins within each lane, then one coherent donor update is issued.
struct Point { unsigned offset; double value; };
struct Queue { const Point* points=nullptr; unsigned count=0; };
class Performance {
    foundry3::AperturePolyphoneme engine_{};
    double colour_=0,opening_=.5;
    static bool valid(Queue q,unsigned frames) noexcept {
        if(q.count>8192||(q.count&&!q.points))return false;
        for(unsigned i=0;i<q.count;++i){
            const auto& p=q.points[i];
            if(p.offset>=(frames?frames:1)||!foundry3::in(p.value,0,1)||
               (i&&p.offset<q.points[i-1].offset))return false;
        }
        return true;
    }
public:
    bool adopt_stopped(const foundry3::Score& s,double sr) noexcept {
        if(!engine_.adopt_stopped(s,sr))return false;
        colour_=0;opening_=.5;return true;
    }
    void reset() noexcept {engine_.reset();colour_=0;opening_=.5;}
    double colour()const noexcept{return colour_;}
    double opening()const noexcept{return opening_;}
    bool note_on(foundry3::Identity k,unsigned lane,double velocity,double elapsed=0,double cents=0) noexcept {
        return engine_.note_on(k,lane,velocity,elapsed,cents);
    }
    bool note_off(foundry3::Identity k) noexcept{return engine_.note_off(k);}
    unsigned note_pressure(foundry3::Identity k,double value) noexcept{return engine_.note_pressure(k,value);}
    void all_notes_off() noexcept{engine_.all_notes_off();}
    bool set_tempo(double bpm,bool sync) noexcept{return engine_.set_tempo(bpm,sync);}
    unsigned active()const noexcept{return engine_.active();}
    // No mutation (including output) on malformed input. A zero-frame call
    // flushes targets but advances neither ramps nor oscillator time.
    // Queue memory and output must be disjoint and externally serialized.
    bool render(foundry3::Stereo* out,unsigned frames,Queue colour={},Queue opening={}) noexcept {
        if(!engine_.generation()||frames>8192||(frames&&!out)||!valid(colour,frames)||!valid(opening,frames))return false;
        unsigned c=0,o=0;
        for(unsigned f=0;f<(frames?frames:1);++f){
            bool changed=false;
            while(c<colour.count&&colour.points[c].offset==f){colour_=colour.points[c++].value;changed=true;}
            while(o<opening.count&&opening.points[o].offset==f){opening_=opening.points[o++].value;changed=true;}
            if(changed)engine_.set_aperture(colour_,opening_);
            if(frames)out[f]=engine_.tick();
        }
        return true;
    }
};
}
