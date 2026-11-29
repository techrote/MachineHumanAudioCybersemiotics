// Refs #622. Actual SDK preset import, controller state and audible note replay.
#include "preset_bank.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <type_traits>
using namespace Steinberg;
using namespace Steinberg::Vst;
using borrowed::check;
namespace fs=std::filesystem;
namespace {
void ok(tresult r,const char* stage){if(r!=kResultOk)throw std::runtime_error(std::string(stage)+": "+std::to_string(r));}
struct Life {
    IComponent* c;IAudioProcessor* p;IEditController* e;
    bool ci=false,ei=false,active=false,running=false;
    ~Life(){if(running)p->setProcessing(false);if(active)c->setActive(false);if(ei)e->terminate();if(ci)c->terminate();}
    guest::control::State save(){MemoryStream s;ok(c->getState(&s),"state");guest::control::State b{};check(s.getSize()==TSize(b.size()),"state size");std::memcpy(b.data(),s.getData(),b.size());return b;}
    void finish(){ok(p->setProcessing(false),"stop");running=false;ok(c->setActive(false),"deactivate");active=false;ok(e->terminate(),"controller terminate");ei=false;ok(c->terminate(),"component terminate");ci=false;}
};
void verifyControls(IEditController* e,const guest::control::Params& q){
    check(e->getParameterCount()==11,"parameter count");
    for(int i=0;i<11;++i){ParameterInfo pi{};ok(e->getParameterInfo(i,pi),"parameter info");check(pi.id==1200u+unsigned(i),"parameter identity");check(std::abs(e->getParamNormalized(pi.id)-q[unsigned(i)])<1e-12,"controller preset state");}
}
using Stereo=std::array<double,2>;
template<class T> std::vector<Stereo> run(const VST3::Hosting::PluginFactory& factory,const VST3::Hosting::ClassInfo& info,HostApplication* host,const FUID& cid,const fs::path& file,unsigned index,int rate,int block){
    auto c=factory.createInstance<IComponent>(info.ID());check(bool(c),"component");FUnknownPtr<IAudioProcessor> p(c.get());check(p.getInterface()!=nullptr,"processor");
    TUID controller{};ok(c->getControllerClassId(controller),"controller ID");IPtr<IEditController> e;
    for(const auto& k:factory.classInfos())if(std::memcmp(k.ID().data(),controller,16)==0)e=factory.createInstance<IEditController>(k.ID());
    check(bool(e),"controller");Life life{c.get(),p.getInterface(),e.get()};ok(c->initialize(host),"component init");life.ci=true;ok(e->initialize(host),"controller init");life.ei=true;
    std::ifstream f(file,std::ios::binary);check(bool(f),"preset open");std::vector<unsigned char> bytes((std::istreambuf_iterator<char>(f)),std::istreambuf_iterator<char>());
    check(bytes.size()==124,"preset extent");const auto state=guest_bank::state(index);check(std::equal(state.begin(),state.end(),bytes.begin()+48),"expected score state");
    guest::control::Params q{};check(guest::control::decode(state.data(),state.size(),q),"GO03 decode");
    MemoryStream stream(bytes.data(),TSize(bytes.size()));check(PresetFile::loadPreset(&stream,cid,c.get(),e.get()),"SDK preset import");check(life.save()==state,"component preset state");verifyControls(e.get(),q);
    FUID wrong;check(wrong.fromString("978B5FAF16CD4A7C826BA2A7026566DC"),"wrong CID");MemoryStream invalid(bytes.data(),TSize(bytes.size()));
    check(!PresetFile::loadPreset(&invalid,wrong,c.get(),e.get())&&life.save()==state,"wrong class rejection");verifyControls(e.get(),q);
    SpeakerArrangement arr[]={SpeakerArr::kStereo,SpeakerArr::kMono,SpeakerArr::kMono};
    ok(p->setBusArrangements(nullptr,0,arr,3),"arrangement");ok(c->activateBus(kEvent,kInput,0,true),"events");for(int i=0;i<3;++i)ok(c->activateBus(kAudio,kOutput,i,i==0),"output activation");
    constexpr int fmt=std::is_same_v<T,float>?kSample32:kSample64;ProcessSetup setup{kRealtime,fmt,block,double(rate)};
    ok(p->setupProcessing(setup),"setup");ok(c->setActive(true),"activate");life.active=true;ok(p->setProcessing(true),"start");life.running=true;
    guest::control::Engine native;check(native.prepare(rate),"native prepare");native.restore(q);
    const float velocity=.7f;std::vector<T> left(block),right(block);T* ptr[]={left.data(),right.data()};
    AudioBusBuffers out[3]{};out[0].numChannels=2;if constexpr(std::is_same_v<T,float>)out[0].channelBuffers32=ptr;else out[0].channelBuffers64=ptr;
    EventList events(4);ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=fmt;d.numOutputs=3;d.outputs=out;d.inputEvents=&events;
    std::vector<Stereo> result;result.reserve(size_t(4*rate));double peak=0;
    for(int pos=0;pos<4*rate;pos+=block){
        const int n=std::min(block,4*rate-pos);d.numSamples=n;events.clear();out[0].silenceFlags=0;
        for(int at:{0,3*rate})if(at>=pos&&at<pos+n){Event v{};v.busIndex=0;v.sampleOffset=at-pos;
            if(at==0){v.type=Event::kNoteOnEvent;v.noteOn.channel=0;v.noteOn.pitch=48;v.noteOn.noteId=1;v.noteOn.velocity=velocity;}
            else{v.type=Event::kNoteOffEvent;v.noteOff.channel=0;v.noteOff.pitch=48;v.noteOff.noteId=1;}
            ok(events.addEvent(v),"event");
        }
        std::fill_n(left.data(),n,T(9));std::fill_n(right.data(),n,T(9));ok(p->process(d),"process");uint64 mask=3;
        for(int i=0;i<n;++i){const int at=pos+i;if(at==0)check(native.on(1,48,0,velocity),"native on");if(at==3*rate)native.off(1);const auto x=native.tick();
            const Stereo actual{double(left[i]),double(right[i])};const Stereo expected{double(T(x.left)),double(T(x.right))};
            for(unsigned ch=0;ch<2;++ch){check(std::isfinite(actual[ch])&&std::abs(actual[ch])<=.52,"finite bound");check(std::abs(actual[ch]-expected[ch])<2e-7,"native preset disagreement");if(actual[ch]!=0)mask&=~(uint64(1)<<ch);peak=std::max(peak,std::abs(actual[ch]));}
            if(at>=3*rate+int(.04*rate))check(actual==Stereo{},"release silence");result.push_back(actual);
        }
        check(out[0].silenceFlags==mask&&out[1].silenceFlags==0&&out[2].silenceFlags==0,"silence flags");
    }
    check(peak>0&&life.save()==state,"nonzero and final state");verifyControls(e.get(),q);life.finish();return result;
}
}
int main(int argc,char** argv){try{
    check(argc==3,"usage: guest_preset_sdk bundle preset-directory");std::string err;auto module=VST3::Hosting::Module::create(argv[1],err);if(!module)throw std::runtime_error(err);
    auto host=owned(new HostApplication);const auto& factory=module->getFactory();factory.setHostContext(host.get());FUID cid;check(cid.fromString(guest_bank::cid),"processor CID");
    unsigned count=0,factories=0,inventory=0;for(const auto& f:fs::directory_iterator(argv[2]))if(f.path().extension()==".vstpreset")++inventory;
    check(inventory==6,"preset inventory");
    for(const auto& info:factory.classInfos())if(info.category()==kVstAudioEffectClass){
        ++factories;check(info.name()=="MHAC Guest Organ"&&info.version()=="0.4.0"&&std::memcmp(info.ID().data(),cid.toTUID(),16)==0,"factory identity");
        for(unsigned k=0;k<guest_bank::names.size();++k){const auto path=fs::path(argv[2])/(std::string(guest_bank::names[k])+".vstpreset");
            for(int rate:{44100,48000,96000}){
                const auto a=run<float>(factory,info,host.get(),cid,path,k,rate,257);const auto b=run<float>(factory,info,host.get(),cid,path,k,rate,1024);check(a==b,"float partition");
                const auto c=run<double>(factory,info,host.get(),cid,path,k,rate,257);const auto d=run<double>(factory,info,host.get(),cid,path,k,rate,1024);check(c==d,"double partition");
                count+=4;std::cout<<"GUEST_PRESET_SDK_CASE index="<<k<<" rate="<<rate<<" renders=4\n";
            }
        }
    }
    check(factories==1&&count==72,"complete matrix");std::cout<<"GUEST_PRESET_SDK_PASS presets=6 renders=72\n";return 0;
}catch(const std::exception& e){std::cerr<<"GUEST_PRESET_SDK_FAIL "<<e.what()<<'\n';return 1;}}
