#pragma once
#include "aperture_polyphoneme.hpp"
#include <algorithm>
#include <cstdint>
#include <functional>
#include <type_traits>

namespace mhac::tts::aperture_engine {
// Audio-owned targets. Separate lanes are merged at the same sample offset,
// last point wins within each lane, then one coherent donor update is issued.
struct Point { unsigned offset; double value; };
struct Queue { const Point* points=nullptr; unsigned count=0; };
// The direct native API retains sample-offset step commands. A VST3 host
// transmits linear curve segments, with the previous target at offset -1.
enum class AutomationMode : std::uint8_t { Step, Linear };
class CurveCursor {
    Queue q_; unsigned next_=0; int previousAt_=-1;
    double previous_,target_=0; unsigned targetAt_=0;
    bool available_=false;
    void load() noexcept {
        available_=next_<q_.count;
        if(!available_)return;
        targetAt_=q_.points[next_].offset;
        do {target_=q_.points[next_++].value;}
        while(next_<q_.count&&q_.points[next_].offset==targetAt_);
    }
public:
    CurveCursor(Queue q,double previous) noexcept:q_(q),previous_(previous){load();}
    bool sample(unsigned frame,double& out) noexcept {
        if(!available_)return false;
        const int at=static_cast<int>(frame),end=static_cast<int>(targetAt_);
        if(at==end){out=previous_=target_;previousAt_=end;load();}
        else {
            // Queues are already validated. Evaluate from the two endpoints,
            // not an accumulated slope; exact endpoint and duplicate semantics.
            out=std::clamp(previous_+(target_-previous_)*double(at-previousAt_)/double(end-previousAt_),0.,1.);
        }
        return true;
    }
};
enum class EventKind : std::uint8_t { On, Off, Pressure, AllOff };
struct Event {
    unsigned offset=0;
    EventKind kind=EventKind::Off;
    foundry3::Identity key{};
    unsigned lane=0;
    double value=0,elapsed=0,cents=0;
};
struct EventQueue { const Event* events=nullptr; unsigned count=0; };
struct EventReport { unsigned accepted=0,refused=0,pressure_voices=0; };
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
    bool valid_events(EventQueue q,unsigned frames) const noexcept {
        if(q.count>8192||(q.count&&(!q.events||!frames)))return false;
        for(unsigned i=0;i<q.count;++i){
            const auto& e=q.events[i];
            if(e.offset>=frames||(i&&e.offset<q.events[i-1].offset))return false;
            switch(e.kind){
            case EventKind::On:
                if(!e.key.valid()||e.lane>=engine_.lane_count()||!foundry3::in(e.value,0,1)||
                   !std::isfinite(e.elapsed)||e.elapsed<0||!std::isfinite(e.cents))return false;
                break;
            case EventKind::Off: if(!e.key.valid())return false;break;
            case EventKind::Pressure:
                if(!e.key.valid()||e.key.internal||!foundry3::in(e.value,0,1))return false;
                break;
            case EventKind::AllOff:break;
            default:return false;
            }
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
    // Processing-epoch stop: discard notes and steal residues, retain spectral ramp.
    void stop_processing() noexcept{engine_.clear_notes();}
    bool set_tempo(double bpm,bool sync) noexcept{return engine_.set_tempo(bpm,sync);}
    unsigned active()const noexcept{return engine_.active();}
    // No mutation (including output) on malformed input. A zero-frame call
    // flushes targets but advances neither ramps nor oscillator time.
    // All queues, report and output must be disjoint and externally serialized.
    // Syntactically valid but unfulfilled events are counted, not rolled back.
    bool render(foundry3::Stereo* out,unsigned frames,Queue colour={},Queue opening={},
                EventQueue notes={},EventReport* report=nullptr) noexcept {
        if(frames&&!out)return false;
        return render_to(frames,colour,opening,notes,report,[out](unsigned f,foundry3::Stereo s) noexcept {out[f]=s;});
    }
    // Host-neutral planar stereo boundary. Valid caller-owned spans must hold
    // frames samples each; queues/report/flags must not alias either span.
    // Silence bits describe the converted samples, not voice activity or tails.
    // Zero-frame flush accepts null spans and reports both channels empty.
    template<class T>
    bool render_planar(T* left,T* right,unsigned frames,Queue colour={},Queue opening={},
                       EventQueue notes={},EventReport* report=nullptr,
                       std::uint64_t* silence=nullptr,AutomationMode mode=AutomationMode::Step) noexcept {
        static_assert(std::is_same_v<T,float>||std::is_same_v<T,double>);
        if(frames>8192)return false;
        if(frames){
            if(!left||!right)return false;
            std::less<const T*> less;
            if(less(left,right+frames)&&less(right,left+frames))return false;
        }
        std::uint64_t flags=3;
        const bool ok=render_to(frames,colour,opening,notes,report,[&](unsigned f,foundry3::Stereo s) noexcept {
            left[f]=static_cast<T>(s.l);right[f]=static_cast<T>(s.r);
            if(left[f]!=T(0))flags&=~std::uint64_t(1);
            if(right[f]!=T(0))flags&=~std::uint64_t(2);
        },mode);
        if(ok&&silence)*silence=flags;
        return ok;
    }
private:
    template<class Write>
    bool render_to(unsigned frames,Queue colour,Queue opening,EventQueue notes,
                   EventReport* report,Write write,AutomationMode mode=AutomationMode::Step) noexcept {
        if(!engine_.generation()||frames>8192||!valid(colour,frames)||!valid(opening,frames)||!valid_events(notes,frames))return false;
        unsigned c=0,o=0,n=0;
        EventReport result{};
        CurveCursor colourCurve(mode==AutomationMode::Linear?colour:Queue{},colour_);
        CurveCursor openingCurve(mode==AutomationMode::Linear?opening:Queue{},opening_);
        for(unsigned f=0;f<(frames?frames:1);++f){
            bool changed=false;
            if(mode==AutomationMode::Linear){
                const bool colourChanged=colourCurve.sample(f,colour_);
                const bool openingChanged=openingCurve.sample(f,opening_);
                changed=colourChanged||openingChanged;
            }else{
                while(c<colour.count&&colour.points[c].offset==f){colour_=colour.points[c++].value;changed=true;}
                while(o<opening.count&&opening.points[o].offset==f){opening_=opening.points[o++].value;changed=true;}
            }
            if(changed)engine_.set_aperture(colour_,opening_);
            // Controls first, then events in caller order, then the sample.
            while(n<notes.count&&notes.events[n].offset==f){
                const auto& e=notes.events[n++];bool accepted=false;
                switch(e.kind){
                case EventKind::On:accepted=note_on(e.key,e.lane,e.value,e.elapsed,e.cents);break;
                case EventKind::Off:accepted=note_off(e.key);break;
                case EventKind::Pressure:{const unsigned voices=note_pressure(e.key,e.value);result.pressure_voices+=voices;accepted=voices!=0;break;}
                case EventKind::AllOff:all_notes_off();accepted=true;break;
                }
                if(accepted)++result.accepted;else ++result.refused;
            }
            if(frames)write(f,engine_.tick());
        }
        if(report)*report=result;
        return true;
    }
};
}
