#include "state.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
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

void wav_le16(std::ofstream& f,std::uint16_t v){char b[2]={char(v&255u),char((v>>8)&255u)};f.write(b,2);}
void wav_le32(std::ofstream& f,std::uint32_t v){char b[4]={char(v&255u),char((v>>8)&255u),char((v>>16)&255u),char((v>>24)&255u)};f.write(b,4);}
void write_wav(const std::filesystem::path& path,const std::vector<double>& samples,unsigned sr){
    std::ofstream f(path,std::ios::binary);require(bool(f),"open module specimen WAV");
    const auto data=static_cast<std::uint32_t>(samples.size()*2u);
    f.write("RIFF",4);wav_le32(f,36u+data);f.write("WAVEfmt ",8);wav_le32(f,16);wav_le16(f,1);wav_le16(f,1);wav_le32(f,sr);wav_le32(f,sr*2u);wav_le16(f,2);wav_le16(f,16);f.write("data",4);wav_le32(f,data);
    for(double x:samples){const auto v=static_cast<std::int16_t>(std::lround(std::clamp(x,-.999,.999)*32767.0));wav_le16(f,static_cast<std::uint16_t>(v));}
}
template<std::size_t N>
void restore_bytes(IComponent* c,const std::array<std::uint8_t,N>& bytes){
    MemoryStream s(const_cast<std::uint8_t*>(bytes.data()),TSize(bytes.size()));
    ok(c->setState(&s),"module specimen setState");
}
std::vector<double> capture_specimen(IComponent* c,IAudioProcessor* proc,bool musical){
    constexpr double rate=48000.0;constexpr int32 block=128;constexpr std::uint64_t totalFrames=std::uint64_t(rate*4.0);
    ProcessSetup setup{kRealtime,kSample32,block,rate};ok(proc->setupProcessing(setup),"module specimen setup");ok(c->setActive(true),"module specimen active");ok(proc->setProcessing(true),"module specimen processing");
    std::vector<float> l(static_cast<std::size_t>(block)),r(static_cast<std::size_t>(block));float* ptr[]{l.data(),r.data()};AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers32=ptr;
    EventList events;events.setMaxSize(16);ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;d.numSamples=block;d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;
    std::vector<double> out;out.reserve(static_cast<std::size_t>(totalFrames));std::array<int16,4> notes{{52,59,64,67}};int current=-1;std::uint64_t rendered=0;double energy=0;
    while(rendered<totalFrames){
        const int second=static_cast<int>(rendered/static_cast<std::uint64_t>(rate));
        const int wanted=musical?std::min(3,second):0;
        if(wanted!=current){
            if(current>=0)add_off(events,notes[static_cast<std::size_t>(current)],100+current);
            add_on(events,notes[static_cast<std::size_t>(wanted)],.84f,100+wanted);
            current=wanted;
        }
        std::fill(l.begin(),l.end(),0.f);std::fill(r.begin(),r.end(),0.f);ok(proc->process(d),"module specimen process");events.clear();
        const auto n=static_cast<std::size_t>(std::min<std::uint64_t>(block,totalFrames-rendered));
        for(std::size_t i=0;i<n;++i){require(std::isfinite(l[i]),"module specimen finite");out.push_back(l[i]);energy+=double(l[i])*l[i];}
        rendered+=n;
    }
    if(current>=0){add_off(events,notes[static_cast<std::size_t>(current)],100+current);(void)render(proc,block,blocks_for(std::uint64_t(proc->getTailSamples())+block,block),events);}
    require(energy>1e-8,"module specimen energy");ok(proc->setProcessing(false),"module specimen stop");ok(c->setActive(false),"module specimen deactivate");return out;
}
void render_module_specimens(IComponent* c,IAudioProcessor* proc,ParamID first,const std::filesystem::path& dir,std::string_view pluginName){
    std::filesystem::create_directories(dir);
    if(first==2100){
        mhac::tts::LogosProjectState spoken{};spoken.phrase=mhac::tts::make_phrase_document("we speak in circuits",101,mhac::tts::PhrasePlaybackMode::OneShot);spoken.patch[1]=.32f;spoken.patch[4]=.78f;spoken.patch[6]=.82f;restore_bytes(c,mhac::tts::encode_logos_project(spoken));
        const auto a=capture_specimen(c,proc,false);write_wav(dir/"logos-loaded-spoken.wav",a,48000);
        mhac::tts::LogosProjectState musical{};musical.phrase=mhac::tts::make_phrase_document("signal becomes song",102,mhac::tts::PhrasePlaybackMode::Loop);musical.patch[1]=.22f;musical.patch[2]=.08f;musical.patch[3]=.60f;musical.patch[6]=.84f;for(std::size_t i=0;i<musical.phrase.count;++i)musical.phrase.performance[i].pitchCents=static_cast<std::int16_t>((i%5u)*120);restore_bytes(c,mhac::tts::encode_logos_project(musical));
        const auto b=capture_specimen(c,proc,true);write_wav(dir/"logos-loaded-musical.wav",b,48000);
    }else if(first==2200){
        mhac::tts::ArticulumProjectState spoken{};spoken.phrase=mhac::tts::make_phrase_document("we speak in circuits",201,mhac::tts::PhrasePlaybackMode::OneShot);spoken.plan=mhac::tts::plan_articulation(spoken.phrase);spoken.automatic=true;spoken.patch[6]=.86f;restore_bytes(c,mhac::tts::encode_articulum_project(spoken));
        const auto a=capture_specimen(c,proc,false);write_wav(dir/"articulum-loaded-spoken.wav",a,48000);
        mhac::tts::ArticulumProjectState musical{};musical.phrase=mhac::tts::make_phrase_document("sha za tha ka ra la ma na",202,mhac::tts::PhrasePlaybackMode::Loop);for(std::size_t i=0;i<musical.phrase.count;++i)musical.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%7u)-3)*110);musical.plan=mhac::tts::plan_articulation(musical.phrase);musical.automatic=true;musical.patch[3]=.18f;musical.patch[6]=.88f;restore_bytes(c,mhac::tts::encode_articulum_project(musical));
        const auto b=capture_specimen(c,proc,true);write_wav(dir/"articulum-loaded-musical.wav",b,48000);
    }else throw std::runtime_error("unknown module specimen plugin");
    std::ofstream note(dir/(std::string(pluginName)+"-evidence.txt"));
    note<<"Rendered from the actually loaded VST3 module at 48 kHz. These specimens demonstrate execution and comparative timbre; they do not establish intelligibility, naturalness, physiological calibration or semantic effectiveness.\\n";
}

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
void exercise_module(const char* path,ParamID first,unsigned pass,const std::filesystem::path* specimenDir){
    auto host=owned(new HostApplication);std::string err;auto module=VST3::Hosting::Module::create(path,err);if(!module)throw std::runtime_error(err);const auto& factory=module->getFactory();factory.setHostContext(host.get());bool found=false;
    require(first==2100||first==2200,"unknown instrument parameter base");
    const std::string expectedProcessor=first==2100?"E3B14C6F32DA44F1A221D9836F4AC587":"5F86D4A1C7284A91B8C12F7DE09A6354";
    const std::string expectedController=first==2100?"8D4750C2B91E4F36A3F7C0125EDE2B9A":"D21A8E9063CF4B109A287E5B4471C2DF";
    const auto infos=factory.classInfos();require(infos.size()==2,"exact factory population");
    unsigned controllers=0,processors=0;
    for(const auto& info:infos){
        if(info.category()==kVstComponentControllerClass){
            require(++controllers==1&&info.ID().toString()==expectedController,"controller role/CID");
            auto ctrl=factory.createInstance<IEditController>(info.ID());require(bool(ctrl),"controller instantiate");
            ok(ctrl->initialize(host.get()),"controller initialize");require(ctrl->getParameterCount()==7,"parameter count");
            for(int32 i=0;i<7;++i){ParameterInfo param{};ok(ctrl->getParameterInfo(i,param),"param info");require(param.id==first+static_cast<ParamID>(i),"parameter identity");}
            ok(ctrl->terminate(),"controller terminate");
        }else if(info.category()==kVstAudioEffectClass){
            require(++processors==1&&info.ID().toString()==expectedProcessor,"processor role/CID");
        }else require(false,"unexpected factory category");
    }
    require(controllers==1&&processors==1,"exact factory roles");
    for(const auto& info:infos)if(info.category()==kVstAudioEffectClass){
        std::cout<<"FACTORY_CIDS "<<expectedProcessor<<" "<<expectedController<<"\n";
        found=true;auto c=factory.createInstance<IComponent>(info.ID());require(bool(c),"component");FUnknownPtr<IAudioProcessor> proc(c.get());require(proc.getInterface()!=nullptr,"processor");ok(c->initialize(host.get()),"initialize");require(c->getBusCount(kAudio,kInput)==0,"unexpected audio input");require(c->getBusCount(kAudio,kOutput)==1,"output count");require(c->getBusCount(kEvent,kInput)==1,"event input");SpeakerArrangement out=SpeakerArr::kStereo;ok(proc->setBusArrangements(nullptr,0,&out,1),"arrangement");ok(c->activateBus(kAudio,kOutput,0,true),"activate audio");ok(c->activateBus(kEvent,kInput,0,true),"activate events");
        const std::array<std::pair<double,int32>,4> configs{{{44100.,1},{48000.,64},{88200.,128},{96000.,511}}};for(const auto& cfg:configs)exercise_session(c.get(),proc.getInterface(),first,cfg.first,cfg.second);
        const auto tail=proc->getTailSamples();const auto latency=proc->getLatencySamples();if(pass==1&&specimenDir)render_module_specimens(c.get(),proc.getInterface(),first,*specimenDir,info.name());ok(c->terminate(),"terminate");std::cout<<"VST_TTS_HOST_PASS name="<<info.name()<<" reload_pass="<<pass<<" configs="<<configs.size()<<" tail="<<tail<<" latency="<<latency<<"\n";break;
    }
    require(found,"no audio component");
}
}
int main(int argc,char** argv){
    try{require(argc==3||argc==4,"usage: mhac_tts_sdk_probe bundle first-param-id [specimen-dir]");const ParamID first=ParamID(std::stoul(argv[2]));std::filesystem::path specimenDir;const std::filesystem::path* specimenPtr=nullptr;if(argc==4){specimenDir=argv[3];specimenPtr=&specimenDir;}for(unsigned pass=1;pass<=2;++pass)exercise_module(argv[1],first,pass,specimenPtr);return 0;}
    catch(const std::exception& e){std::cerr<<"VST_TTS_HOST_FAIL "<<e.what()<<"\n";return 1;}
}
