#include "state.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace Steinberg;
using namespace Steinberg::Vst;
using namespace mhac::tts;

namespace {
void require(bool ok,const char* where){if(!ok)throw std::runtime_error(where);}
void ok(tresult r,const char* where){if(r!=kResultOk)throw std::runtime_error(std::string(where)+" result="+std::to_string(r));}
void le16(std::ofstream& f,std::uint16_t v){char b[2]={char(v&255u),char((v>>8)&255u)};f.write(b,2);}
void le32(std::ofstream& f,std::uint32_t v){char b[4]={char(v&255u),char((v>>8)&255u),char((v>>16)&255u),char((v>>24)&255u)};f.write(b,4);}
void wav(const std::filesystem::path& path,const std::vector<double>& x,unsigned sr){
    std::ofstream f(path,std::ios::binary);require(bool(f),"open WAV");
    const auto data=static_cast<std::uint32_t>(x.size()*2u);
    f.write("RIFF",4);le32(f,36u+data);f.write("WAVEfmt ",8);le32(f,16);le16(f,1);le16(f,1);le32(f,sr);le32(f,sr*2u);le16(f,2);le16(f,16);f.write("data",4);le32(f,data);
    for(double y:x){const auto s=static_cast<std::int16_t>(std::lround(std::clamp(y,-.999,.999)*32767.0));le16(f,static_cast<std::uint16_t>(s));}
}
void add_on(EventList& events,int pitch,float velocity,int id){
    Event e{};e.type=Event::kNoteOnEvent;e.busIndex=0;e.noteOn.channel=0;e.noteOn.pitch=static_cast<int16>(pitch);e.noteOn.tuning=0;e.noteOn.velocity=velocity;e.noteOn.noteId=id;require(events.addEvent(e)==kResultOk,"note on");
}
void add_off(EventList& events,int pitch,int id){
    Event e{};e.type=Event::kNoteOffEvent;e.busIndex=0;e.noteOff.channel=0;e.noteOff.pitch=static_cast<int16>(pitch);e.noteOff.tuning=0;e.noteOff.velocity=0;e.noteOff.noteId=id;require(events.addEvent(e)==kResultOk,"note off");
}
template<std::size_t N>
void restore(IComponent* component,const std::array<std::uint8_t,N>& bytes){
    MemoryStream stream(const_cast<std::uint8_t*>(bytes.data()),TSize(bytes.size()));
    ok(component->setState(&stream),"set authored state");
}
}

int main(int argc,char** argv){
    try{
        require(argc>=5,"usage: mhac_tts_audition <bundle.vst3> <logos|articulum> <text> <output.wav> [midi-note] [seconds]");
        const std::string mode=argv[2];
        const std::string text=argv[3];
        const std::filesystem::path output=argv[4];
        const int note=argc>5?std::stoi(argv[5]):57;
        const double seconds=argc>6?std::stod(argv[6]):5.0;
        require(note>=0&&note<=127&&std::isfinite(seconds)&&seconds>.1&&seconds<=60.0,"audition arguments");

        auto host=owned(new HostApplication);
        std::string error;
        auto module=VST3::Hosting::Module::create(argv[1],error);
        if(!module)throw std::runtime_error(error);
        auto factory=module->getFactory();
        factory.setHostContext(host.get());

        IPtr<IComponent> component;
        FUnknownPtr<IAudioProcessor> processor;
        for(const auto& info:factory.classInfos()){
            if(info.category()!=kVstAudioEffectClass)continue;
            component=factory.createInstance<IComponent>(info.ID());
            if(component){processor=FUnknownPtr<IAudioProcessor>(component);break;}
        }
        require(component&&processor.getInterface(),"audio component");
        ok(component->initialize(host.get()),"initialize");
        require(component->getBusCount(kAudio,kInput)==0&&component->getBusCount(kAudio,kOutput)==1,"bus topology");
        SpeakerArrangement out=SpeakerArr::kStereo;
        ok(processor->setBusArrangements(nullptr,0,&out,1),"arrangement");
        ok(component->activateBus(kAudio,kOutput,0,true),"activate output");
        ok(component->activateBus(kEvent,kInput,0,true),"activate notes");

        if(mode=="logos"){
            LogosProjectState s{};
            s.phrase=make_phrase_document(text,4001,PhrasePlaybackMode::OneShot);
            require(s.phrase.valid()&&!s.phrase.truncated,"LOGOS phrase");
            s.patch[1]=.27f;s.patch[4]=.78f;s.patch[6]=.82f;
            restore(component.get(),encode_logos_project(s));
        }else if(mode=="articulum"){
            ArticulumProjectState s{};
            s.phrase=make_phrase_document(text,5001,PhrasePlaybackMode::OneShot);
            require(s.phrase.valid()&&!s.phrase.truncated,"ARTICULUM phrase");
            s.plan=plan_articulation(s.phrase);
            require(s.plan.valid(),"ARTICULUM articulation plan");
            s.automatic=true;s.patch[6]=.86f;
            restore(component.get(),encode_articulum_project(s));
        }else{
            throw std::runtime_error("mode must be logos or articulum");
        }

        constexpr double sampleRate=48000.0;
        constexpr int32 block=128;
        ProcessSetup setup{kRealtime,kSample32,block,sampleRate};
        ok(processor->setupProcessing(setup),"setup");
        ok(component->setActive(true),"active");
        ok(processor->setProcessing(true),"processing");

        EventList events;events.setMaxSize(8);add_on(events,note,.86f,9001);
        std::vector<float> left(block),right(block);float* ptr[]{left.data(),right.data()};
        AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers32=ptr;
        ProcessData data{};data.processMode=kRealtime;data.symbolicSampleSize=kSample32;data.numSamples=block;data.numOutputs=1;data.outputs=&bus;data.inputEvents=&events;
        const auto total=static_cast<std::uint64_t>(std::ceil(seconds*sampleRate));
        std::vector<double> audio;audio.reserve(static_cast<std::size_t>(total));
        std::uint64_t rendered=0;double energy=0;
        while(rendered<total){
            std::fill(left.begin(),left.end(),0.f);std::fill(right.begin(),right.end(),0.f);
            ok(processor->process(data),"process");
            events.clear();
            const auto n=static_cast<std::size_t>(std::min<std::uint64_t>(block,total-rendered));
            for(std::size_t i=0;i<n;++i){
                require(std::isfinite(left[i]),"finite audio");
                audio.push_back(left[i]);energy+=double(left[i])*left[i];
            }
            rendered+=n;
        }
        require(energy>1e-8,"audition produced silence");
        add_off(events,note,9001);
        for(unsigned i=0;i<4u+processor->getTailSamples()/block;++i){
            std::fill(left.begin(),left.end(),0.f);std::fill(right.begin(),right.end(),0.f);ok(processor->process(data),"release process");events.clear();
        }
        ok(processor->setProcessing(false),"stop");
        ok(component->setActive(false),"deactivate");
        ok(component->terminate(),"terminate");

        wav(output,audio,48000);
        std::cout<<"VST_TTS_AUDITION_PASS "<<mode<<" text=\""<<text<<"\" output="<<output.string()<<"\n";
        return 0;
    }catch(const std::exception& e){
        std::cerr<<"VST_TTS_AUDITION_FAIL "<<e.what()<<"\n";
        return 1;
    }
}
