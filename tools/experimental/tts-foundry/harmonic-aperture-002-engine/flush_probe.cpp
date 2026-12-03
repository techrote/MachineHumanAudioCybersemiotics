// Author-side source-body test, NOT SDK types, ABI, module or host qualification.
#include "host_bridge.hpp"
#include <array>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <type_traits>
#include <vector>
using int32=int; using Sample32=float; using Sample64=double;
using tresult=int; using ParamID=unsigned;
constexpr int kResultOk=0,kResultTrue=0,kResultFalse=1,kSample32=0,kSample64=1;
constexpr ParamID colourID=2500,openingID=2501;
namespace ap=mhac::tts::aperture_engine;
namespace Steinberg::Vst {
struct Event {
    enum { kNoteOnEvent,kNoteOffEvent,kPolyPressureEvent };
    int32 busIndex=0,sampleOffset=0,type=kNoteOnEvent;
    struct Note {int32 noteId=0,channel=0,pitch=60;double velocity=.7,tuning=0,pressure=.5;} noteOn,noteOff,polyPressure;
};
}
struct ParameterQueue {
    ParamID id; std::vector<ap::Point> points;
    ParamID getParameterId() const {return id;}
    int32 getPointCount() const {return int32(points.size());}
    int getPoint(int32 i,int32& at,double& v) const {at=int32(points.at(i).offset);v=points.at(i).value;return kResultTrue;}
};
struct ParameterChanges {
    std::vector<ParameterQueue*> queues;
    int32 getParameterCount() const {return int32(queues.size());}
    ParameterQueue* getParameterData(int32 i) const {return queues.at(i);}
};
struct EventList {
    std::vector<Steinberg::Vst::Event> events;
    int32 getEventCount() const {return int32(events.size());}
    int getEvent(int32 i,Steinberg::Vst::Event& e) const {e=events.at(i);return kResultOk;}
};
struct Bus { int32 numChannels=2; std::uint64_t silenceFlags=99; Sample32** channelBuffers32=nullptr;Sample64** channelBuffers64=nullptr;};
struct ProcessData {int32 numSamples=0,numInputs=0,numOutputs=0,symbolicSampleSize=kSample32;Bus* outputs=nullptr;ParameterChanges* inputParameterChanges=nullptr;EventList* inputEvents=nullptr;};
struct Fixture {
    ap::HostBridge bridge_{};
    std::array<ap::Point,ap::hostLimit> colour_{},opening_{};
    std::array<ap::Event,ap::hostLimit> notes_{};
    bool active_=true;
    struct {int32 maxSamplesPerBlock=128;} processSetup;
    struct BusInfo {bool isActive() const {return true;}} info;
    BusInfo* getAudioOutput(int) {return &info;}
    int canProcessSampleSize(int32 size) {return size==kSample32||size==kSample64?kResultTrue:kResultFalse;}
    // Generated verbatim from the real candidate method except its signature.
    #include "process_body.inc"
};
void check(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
ap::SpectralState state(double c,double o){ap::SpectralState b;check(ap::encode_spectral({c,o},b),"encode");return b;}
void saved(Fixture& f,double c,double o){ap::SpectralState b;check(f.bridge_.save_state(b)&&b==state(c,o),"state readback");}
template<class T> struct Buffers {
    std::array<T,128> l{},r{};T* ptr[2]={l.data(),r.data()}; Bus bus;
    Buffers(){if constexpr(std::is_same_v<T,float>)bus.channelBuffers32=ptr;else bus.channelBuffers64=ptr;}
    ProcessData data(){ProcessData d;d.numSamples=128;d.numOutputs=1;d.outputs=&bus;d.symbolicSampleSize=std::is_same_v<T,float>?kSample32:kSample64;return d;}
    bool exact(const Buffers& b)const{return std::memcmp(l.data(),b.l.data(),sizeof(l))==0&&std::memcmp(r.data(),b.r.data(),sizeof(r))==0;}
};
template<class T> unsigned trial(double sr,int shape){
    Fixture f;ap::HostBridge ref;check(f.bridge_.prepare(sr,128)&&ref.prepare(sr,128),"prepare");
    Buffers<T> a,b;auto d=a.data();EventList events;events.events.emplace_back();d.inputEvents=&events;
    ap::Event note{};check(ap::translate_note(note,0,ap::EventKind::On,0,0,60,.7),"translate");
    check(f.process(d)==kResultOk&&ref.process(b.l.data(),b.r.data(),128,{},{},{&note,1})&&a.exact(b),"warmup parity");
    auto pending=state(.3,.9);check(f.bridge_.request_state(pending.data(),pending.size())&&ref.request_state(pending.data(),pending.size()),"recall");
    Bus descriptor;descriptor.numChannels=shape==1?0:2;descriptor.silenceFlags=99;
    ProcessData flush;flush.symbolicSampleSize=d.symbolicSampleSize;flush.numOutputs=shape?1:0;flush.outputs=shape?&descriptor:nullptr;
    ParameterQueue q{openingID,{{0,.7}}};ParameterChanges changes{{&q}};flush.inputParameterChanges=&changes;
    // Every invalid attempt must preserve pending recall and output metadata.
    auto bad=flush;Bus badbus;badbus.numChannels=1;badbus.silenceFlags=99;bad.numOutputs=1;bad.outputs=&badbus;
    check(f.process(bad)==kResultFalse&&badbus.silenceFlags==99,"mono refused");
    bad.outputs=nullptr;check(f.process(bad)==kResultFalse,"missing descriptor refused");
    bad=flush;badbus.numChannels=0;bad.numSamples=1;bad.numOutputs=1;bad.outputs=&badbus;
    check(f.process(bad)==kResultFalse&&badbus.silenceFlags==99,"positive zero-channel refused");
    bad=flush;ParameterQueue invalid{colourID,{{1,.1}}};ParameterChanges invalidChanges{{&invalid}};bad.inputParameterChanges=&invalidChanges;
    check(f.process(bad)==kResultFalse&&descriptor.silenceFlags==99,"invalid offset refused");
    bad=flush;bad.inputEvents=&events;check(f.process(bad)==kResultFalse&&descriptor.silenceFlags==99,"zero-frame note refused");
    saved(f,.3,.9);
    check(f.process(flush)==kResultOk,"valid flush shape rejected");
    if(shape)check(descriptor.silenceFlags==(shape==1?0u:3u),"silence bits");
    saved(f,.3,.7);
    ap::Point opening{0,.7};
    // No reference flush: apply equivalent recall/automation at next sample.
    // Equality therefore also detects time advancement during the flush.
    d.inputEvents=nullptr;
    check(f.process(d)==kResultOk&&ref.process(b.l.data(),b.r.data(),128,{},{&opening,1})&&a.exact(b),"flush advanced time or changed voice state");
    return 256;
}
int main(){try{unsigned frames=0,cases=0;for(double sr:{8000.,16000.,44100.,48000.,96000.,192000.})for(int shape=0;shape<3;++shape){frames+=trial<float>(sr,shape);frames+=trial<double>(sr,shape);cases+=2;}std::cout<<"PASS cases="<<cases<<" exact_stereo_frames="<<frames<<" invalid_attempts="<<cases*5<<"\n";}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<'\n';return 1;}}
