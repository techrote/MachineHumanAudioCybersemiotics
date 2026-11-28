#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <vector>
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
void require(bool b,const char* where){if(!b)throw std::runtime_error(where);}
void ok(tresult r,const char* where){if(r!=kResultOk)throw std::runtime_error(std::string(where)+" result="+std::to_string(r));}
std::vector<std::uint8_t> save(IComponent* c){MemoryStream s;ok(c->getState(&s),"getState");require(s.getSize()>0&&s.getSize()<65536,"state size");auto* p=reinterpret_cast<const std::uint8_t*>(s.getData());return {p,p+s.getSize()};}
void restore(IComponent* c,const std::vector<std::uint8_t>& b){MemoryStream s(const_cast<std::uint8_t*>(b.data()),TSize(b.size()));ok(c->setState(&s),"setState");}
void reject_restore(IComponent* c,std::vector<std::uint8_t> b){require(!b.empty(),"reject state bytes");b[0]^=0x7f;MemoryStream s(b.data(),TSize(b.size()));require(c->setState(&s)!=kResultOk,"malformed state accepted");}
void add_on(EventList& events,int16 pitch,float velocity,int32 id,int32 offset=0){Event e{};e.type=Event::kNoteOnEvent;e.sampleOffset=offset;e.busIndex=0;e.noteOn.channel=0;e.noteOn.pitch=pitch;e.noteOn.tuning=0;e.noteOn.velocity=velocity;e.noteOn.noteId=id;require(events.addEvent(e)==kResultOk,"note on event");}
void add_off(EventList& events,int16 pitch,int32 id,int32 offset=0){Event e{};e.type=Event::kNoteOffEvent;e.sampleOffset=offset;e.busIndex=0;e.noteOff.channel=0;e.noteOff.pitch=pitch;e.noteOff.velocity=0;e.noteOff.noteId=id;e.noteOff.tuning=0;require(events.addEvent(e)==kResultOk,"note off event");}
struct RenderStats{double energy=0;unsigned nonzero=0;double lastPeak=0;};
RenderStats render(IAudioProcessor* proc,int32 block,unsigned blocks,EventList& events){
    std::vector<float> l(static_cast<std::size_t>(block));std::vector<float> r(static_cast<std::size_t>(block));float* ptr[]{l.data(),r.data()};AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers32=ptr;
    ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;d.numSamples=block;d.numInputs=0;d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;RenderStats s{};
    for(unsigned b=0;b<blocks;++b){
        std::fill(l.begin(),l.end(),0.f);std::fill(r.begin(),r.end(),0.f);bus.silenceFlags=0;ok(proc->process(d),"audio process");double peak=0;
        for(int32 i=0;i<block;++i){require(std::isfinite(l[std::size_t(i)])&&std::isfinite(r[std::size_t(i)]),"nonfinite audio");require(std::abs(l[std::size_t(i)])<=1.01f&&std::abs(r[std::size_t(i)])<=1.01f,"unbounded audio");const double a=std::max(std::abs(double(l[std::size_t(i)])),std::abs(double(r[std::size_t(i)])));peak=std::max(peak,a);s.energy+=double(l[std::size_t(i)])*l[std::size_t(i)]+double(r[std::size_t(i)])*r[std::size_t(i)];if(a!=0)++s.nonzero;}
        if(b+1==blocks)s.lastPeak=peak;events.clear();
    }
    return s;
}
unsigned blocks_for(std::uint64_t frames,int32 block){return unsigned((frames+std::uint64_t(block)-1)/std::uint64_t(block));}
void exercise_session(IComponent* c,IAudioProcessor* proc,ParamID first,double rate,int32 block){
    ProcessSetup setup{kRealtime,kSample32,block,rate};ok(proc->setupProcessing(setup),"setup");ok(c->setActive(true),"active");ok(proc->setProcessing(true),"processing");
    const auto original=save(c);ParameterChanges changes(1);int32 qi=0,pi=0;auto* q=changes.addParameterData(first,qi);require(q,"param queue");ok(q->addPoint(0,.731,pi),"param point");ProcessData flush{};flush.processMode=kRealtime;flush.symbolicSampleSize=kSample32;flush.inputParameterChanges=&changes;ok(proc->process(flush),"flush");const auto changed=save(c);require(changed!=original,"state did not change");restore(c,original);
    EventList events;events.setMaxSize(16);auto restored=render(proc,block,1,events);require(restored.lastPeak==0,"state restoration did not silence engine");require(save(c)==original,"restore roundtrip");reject_restore(c,original);
    ParameterChanges bad(1);int32 bqi=0,bpi=0;auto* bq=bad.addParameterData(first,bqi);require(bq,"bad param queue");ok(bq->addPoint(0,std::numeric_limits<ParamValue>::quiet_NaN(),bpi),"bad param point");ProcessData badFlush{};badFlush.processMode=kRealtime;badFlush.symbolicSampleSize=kSample32;badFlush.inputParameterChanges=&bad;require(proc->process(badFlush)!=kResultOk,"nonfinite automation accepted");restore(c,original);render(proc,block,1,events);

    add_on(events,60,.8f,1);auto a=render(proc,block,blocks_for(1024,block),events);require(a.energy>1e-8&&a.nonzero>0,"first note silent");
    add_on(events,67,.7f,2);auto b=render(proc,block,blocks_for(512,block),events);require(b.energy>1e-8,"second note silent");
    add_off(events,60,1);auto held=render(proc,block,blocks_for(512,block),events);require(held.energy>1e-8,"earlier note-off killed later note");
    add_off(events,67,2);const auto tail=proc->getTailSamples();auto released=render(proc,block,blocks_for(std::uint64_t(tail)+std::uint64_t(block)*2u,block),events);require(released.lastPeak==0,"note-off tail never reached exact silence");

    add_on(events,62,.6f,-1);render(proc,block,blocks_for(256,block),events);add_on(events,62,.7f,-1);render(proc,block,blocks_for(256,block),events);add_off(events,62,-1);auto repeated=render(proc,block,blocks_for(512,block),events);require(repeated.energy>1e-8,"anonymous repeated-pitch ownership failed");add_off(events,62,-1);auto repeatedOff=render(proc,block,blocks_for(std::uint64_t(tail)+std::uint64_t(block)*2u,block),events);require(repeatedOff.lastPeak==0,"anonymous repeated-pitch final release failed");

    add_on(events,65,.7f,7);render(proc,block,blocks_for(256,block),events);add_on(events,65,0.f,7);auto zeroVelocity=render(proc,block,blocks_for(std::uint64_t(tail)+std::uint64_t(block)*2u,block),events);require(zeroVelocity.lastPeak==0,"velocity-zero note-on failed to release");

    add_on(events,69,.7f,9);auto live=render(proc,block,blocks_for(512,block),events);require(live.energy>1e-8,"pre-stop note silent");ok(proc->setProcessing(false),"stop");ok(proc->setProcessing(true),"restart");auto restarted=render(proc,block,1,events);require(restarted.lastPeak==0,"processing restart retained note/excitation");
    ok(proc->setProcessing(false),"stop final");ok(c->setActive(false),"deactivate");
}
void exercise_module(const char* path,ParamID first,unsigned pass){
    auto host=owned(new HostApplication);std::string err;auto module=VST3::Hosting::Module::create(path,err);if(!module)throw std::runtime_error(err);const auto& factory=module->getFactory();factory.setHostContext(host.get());bool found=false;
    for(const auto& info:factory.classInfos())if(info.category()==kVstAudioEffectClass){
        found=true;auto c=factory.createInstance<IComponent>(info.ID());require(bool(c),"component");FUnknownPtr<IAudioProcessor> proc(c.get());require(proc.getInterface()!=nullptr,"processor");ok(c->initialize(host.get()),"initialize");require(c->getBusCount(kAudio,kInput)==0,"unexpected audio input");require(c->getBusCount(kAudio,kOutput)==1,"output count");require(c->getBusCount(kEvent,kInput)==1,"event input");SpeakerArrangement out=SpeakerArr::kStereo;ok(proc->setBusArrangements(nullptr,0,&out,1),"arrangement");ok(c->activateBus(kAudio,kOutput,0,true),"activate audio");ok(c->activateBus(kEvent,kInput,0,true),"activate events");
        const std::array<std::pair<double,int32>,4> configs{{{44100.,1},{48000.,64},{88200.,128},{96000.,511}}};for(const auto& cfg:configs)exercise_session(c.get(),proc.getInterface(),first,cfg.first,cfg.second);
        const auto tail=proc->getTailSamples();const auto latency=proc->getLatencySamples();ok(c->terminate(),"terminate");std::cout<<"VST_TTS_HOST_PASS name="<<info.name()<<" reload_pass="<<pass<<" configs="<<configs.size()<<" tail="<<tail<<" latency="<<latency<<"\n";break;
    }
    require(found,"no audio component");
}
}
int main(int argc,char** argv){
    try{require(argc==3,"usage: mhac_tts_sdk_probe bundle first-param-id");const ParamID first=ParamID(std::stoul(argv[2]));for(unsigned pass=1;pass<=2;++pass)exercise_module(argv[1],first,pass);return 0;}
    catch(const std::exception& e){std::cerr<<"VST_TTS_HOST_FAIL "<<e.what()<<"\n";return 1;}
}
