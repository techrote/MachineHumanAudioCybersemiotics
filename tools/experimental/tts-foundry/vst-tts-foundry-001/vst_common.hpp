#pragma once
#include "state.hpp"
#include "mono_notes.hpp"
#include "../../vst-mainline/state_bridge.hpp"
#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/vsteditcontroller.h"
#include "public.sdk/source/vst/vstparameters.h"
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include <array>
#include <cmath>
#include <type_traits>

namespace mhac::tts::vst {
using namespace Steinberg;
using namespace Steinberg::Vst;

inline bool read_exact(IBStream* s,void* data,int32 bytes){int32 n=0;return s&&bytes>=0&&s->read(data,bytes,&n)==kResultOk&&n==bytes;}
inline tresult write_exact(IBStream* s,const void* data,int32 bytes){if(!s||bytes<0)return kResultFalse;int32 n=0;return s->write(const_cast<void*>(data),bytes,&n)==kResultOk&&n==bytes?kResultOk:kResultFalse;}

template<std::size_t Bytes>
inline bool read_state(IBStream* s,std::array<std::uint8_t,Bytes>& b){int32 n=0;return s&&s->read(b.data(),int32(b.size()),&n)==kResultOk&&n==int32(b.size());}
template<std::size_t Bytes>
inline tresult write_state(IBStream* s,const std::array<std::uint8_t,Bytes>& b){if(!s)return kResultFalse;int32 n=0;return s->write(const_cast<std::uint8_t*>(b.data()),int32(b.size()),&n)==kResultOk&&n==int32(b.size())?kResultOk:kResultFalse;}

struct ParamCursor {
    IParamValueQueue* q=nullptr;int32 index=0,count=0,offset=0,frames=0;ParamValue value=0;bool pending=false,malformed=false;
    bool valid_offset(int32 x) const noexcept {return frames==0?x==0:(x>=0&&x<frames);}
    void next(){
        pending=false;
        if(malformed)return;
        while(index<count){
            int32 nextOffset=0;ParamValue nextValue=0;
            if(q->getPoint(index++,nextOffset,nextValue)!=kResultTrue){malformed=true;return;}
            if(!valid_offset(nextOffset)||!std::isfinite(nextValue)){malformed=true;return;}
            offset=nextOffset;value=nextValue;pending=true;return;
        }
    }
    void init(IParamValueQueue* queue,int32 frameCount){q=queue;frames=frameCount;count=q->getPointCount();next();}
};

struct EventCursor {
    IEventList* list=nullptr;int32 index=0,count=0,frames=0;Event event{};bool pending=false,malformed=false;
    explicit EventCursor(IEventList* l,int32 frameCount):list(l),count(l?l->getEventCount():0),frames(frameCount){next();}
    bool valid_offset(int32 x) const noexcept {return frames>0&&x>=0&&x<frames;}
    void next(){
        pending=false;
        if(malformed)return;
        while(index<count){
            Event candidate{};
            if(list->getEvent(index++,candidate)!=kResultOk){malformed=true;return;}
            if(!valid_offset(candidate.sampleOffset)){malformed=true;return;}
            event=candidate;pending=true;return;
        }
    }
};

template<class T,class Engine>
inline tresult render_mono_to_host(ProcessData& d,Engine& engine,T** out){
    if(!out||d.outputs[0].numChannels<1||d.outputs[0].numChannels>2)return kResultFalse;const int32 channels=d.outputs[0].numChannels;
    for(int32 c=0;c<channels;++c)if(!out[c])return kResultFalse;bool silent=true;
    for(int32 i=0;i<d.numSamples;++i){const T y=T(engine.tick());silent&=y==T(0);for(int32 c=0;c<channels;++c)out[c][i]=y;}
    d.outputs[0].silenceFlags=silent?((uint64(1)<<channels)-1):0;return kResultOk;
}

} // namespace mhac::tts::vst
