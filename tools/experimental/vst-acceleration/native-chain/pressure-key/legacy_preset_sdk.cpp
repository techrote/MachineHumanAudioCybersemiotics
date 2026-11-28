// Refs #632. Original frozen preset -> actual old/new module and controller.
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <iterator>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace fs=std::filesystem;
namespace {
using Bytes=std::vector<unsigned char>;
void need(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
void ok(tresult v,const char* msg){if(v!=kResultOk)throw std::runtime_error(std::string(msg)+": "+std::to_string(v));}
Bytes read(const fs::path& p){std::ifstream f(p,std::ios::binary);need(bool(f),"fixture open");return Bytes(std::istreambuf_iterator<char>(f),std::istreambuf_iterator<char>());}
void state(IComponent* c,const Bytes& expected){
    MemoryStream stream;ok(c->getState(&stream),"component save");
    need(stream.getSize()==TSize(expected.size())&&std::memcmp(stream.getData(),expected.data(),expected.size())==0,"component bytes");
}
struct Life {
    IComponent* c; IAudioProcessor* p; IEditController* e;
    bool ci=false,ei=false,active=false,running=false;
    ~Life(){if(running)p->setProcessing(false);if(active)c->setActive(false);if(ei)e->terminate();if(ci)c->terminate();}
};
struct Result {std::map<ParamID,double> params;std::vector<float> audio;};
struct Spec {const char* module;const char* cid;unsigned count;};
constexpr Spec specs[]={{"MHACOrbitLantern","24C15B793B8C4F4B98275F233EE969C4",17},
 {"MHACHarmonicMemoryBank","AE00577BADF94D9C8F2FB9D04991475C",4},
 {"MHACPalimpsestShuttle","58F3C28ABA5142D1AF75DF83173B962E",5}};
Result run(const fs::path& bundle,const fs::path& preset,Bytes expected,const Spec& spec,HostApplication* host,bool instrument){
    std::string error;auto module=VST3::Hosting::Module::create(bundle.string(),error);if(!module)throw std::runtime_error(error);
    const auto& factory=module->getFactory();factory.setHostContext(host);
    FUID cid;need(cid.fromString(spec.cid),"CID format");
    for(const auto& info:factory.classInfos()){
        if(info.category()!=kVstAudioEffectClass)continue;
        need(std::memcmp(info.ID().data(),cid.toTUID(),16)==0,"factory CID");
        auto c=factory.createInstance<IComponent>(info.ID());need(bool(c),"component create");
        FUnknownPtr<IAudioProcessor> proc(c.get());need(proc.getInterface()!=nullptr,"audio processor");
        TUID controllerID{};ok(c->getControllerClassId(controllerID),"controller CID");
        IPtr<IEditController> edit;
        for(const auto& ctrl:factory.classInfos())if(std::memcmp(ctrl.ID().data(),controllerID,16)==0)edit=factory.createInstance<IEditController>(ctrl.ID());
        need(bool(edit),"controller create");
        Life life{c.get(),proc.getInterface(),edit.get()};
        ok(c->initialize(host),"initialize");life.ci=true;
        ok(edit->initialize(host),"controller initialize");life.ei=true;
        auto file=read(preset);MemoryStream stream(file.data(),TSize(file.size()));
        need(PresetFile::loadPreset(&stream,cid,c.get(),edit.get()),"SDK preset load");
        state(c.get(),expected);
        FUID wrong;need(wrong.fromString(instrument?specs[1].cid:specs[0].cid),"wrong CID setup");
        MemoryStream wrongStream(file.data(),TSize(file.size()));
        need(!PresetFile::loadPreset(&wrongStream,wrong,c.get(),edit.get()),"wrong CID accepted");
        state(c.get(),expected);
        Result result;
        for(int32 i=0;i<edit->getParameterCount();++i){
            ParameterInfo pi{};ok(edit->getParameterInfo(i,pi),"parameter info");
            double v=edit->getParamNormalized(pi.id);
            need(std::isfinite(v)&&v>=0&&v<=1,"controller range");
            need(result.params.emplace(pi.id,v).second,"duplicate parameter ID");
        }
        need(!result.params.empty(),"empty controller");
        SpeakerArrangement arr=SpeakerArr::kStereo;
        ok(proc->setBusArrangements(instrument?nullptr:&arr,instrument?0:1,&arr,1),"bus arrangement");
        if(instrument)ok(c->activateBus(kEvent,kInput,0,true),"event bus");
        else {
            ok(c->activateBus(kAudio,kInput,0,true),"main input");
            if(c->getBusCount(kAudio,kInput)>1)ok(c->activateBus(kAudio,kInput,1,false),"legacy auxiliary disabled");
        }
        ok(c->activateBus(kAudio,kOutput,0,true),"main output");
        constexpr int rate=48000,block=257,total=rate*2;
        ProcessSetup setup{kRealtime,kSample32,block,double(rate)};
        ok(proc->setupProcessing(setup),"setup");
        ok(c->setActive(true),"activate");life.active=true;
        ok(proc->setProcessing(true),"start");life.running=true;state(c.get(),expected);
        float l[block]{},r[block]{},ol[block]{},orr[block]{};
        float* inPtr[]={l,r};float* outPtr[]={ol,orr};
        AudioBusBuffers in{},out{};in.numChannels=out.numChannels=2;in.channelBuffers32=inPtr;out.channelBuffers32=outPtr;
        EventList events(8);ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;
        d.numInputs=instrument?0:1;d.inputs=instrument?nullptr:&in;d.numOutputs=1;d.outputs=&out;d.inputEvents=instrument?&events:nullptr;
        result.audio.reserve(total*2);
        for(int pos=0;pos<total;pos+=block){
            int n=std::min(block,total-pos);d.numSamples=n;events.clear();
            if(instrument)for(int t:{0,rate/2})if(t>=pos&&t<pos+n){
                Event e{};e.busIndex=0;e.sampleOffset=t-pos;
                if(t==0){e.type=Event::kNoteOnEvent;e.noteOn.channel=0;e.noteOn.pitch=57;e.noteOn.noteId=1;e.noteOn.velocity=.7f;}
                else {e.type=Event::kNoteOffEvent;e.noteOff.channel=0;e.noteOff.pitch=57;e.noteOff.noteId=1;}
                ok(events.addEvent(e),"note event");
            }
            for(int j=0;j<n;++j){int t=pos+j;double phase=6.283185307179586*t/rate;
                l[j]=t<rate/2?float(.15*std::sin(220*phase)+.1*std::sin(330*phase)):0.f;
                r[j]=t<rate/2?float(.12*std::sin(220*phase)-.07*std::sin(440*phase)):0.f;
                ol[j]=orr[j]=9.f;
            }
            in.silenceFlags=pos>=rate/2?3:0;out.silenceFlags=0;
            ok(proc->process(d),"process");
            for(int j=0;j<n;++j)for(float v:{ol[j],orr[j]}){need(std::isfinite(v)&&std::abs(v)<=1.f,"bounded render");result.audio.push_back(v);}
        }
        state(c.get(),expected);
        ok(proc->setProcessing(false),"stop");life.running=false;
        ok(c->setActive(false),"deactivate");life.active=false;
        state(c.get(),expected);
        ok(edit->terminate(),"controller terminate");life.ei=false;ok(c->terminate(),"terminate");life.ci=false;
        return result;
    }
    throw std::runtime_error("audio factory absent");
}
}
int main(int argc,char** argv){
    try{
        need(argc==3,"usage: legacy_preset_sdk frozen-dir upgraded-modules-dir");
        auto host=owned(new HostApplication);fs::path old=argv[1],upgraded=argv[2];
        unsigned cases=0,failures=0;
        for(const auto& spec:specs){
            std::vector<fs::path> files;
            for(const auto& e:fs::directory_iterator(old/"presets"/spec.module))if(e.path().extension()==".vstpreset")files.push_back(e.path());
            std::sort(files.begin(),files.end());need(files.size()==spec.count,"preset count");
            auto bundle=std::string(spec.module)+".vst3";
            for(const auto& file:files){
                ++cases;
                try{
                    auto oldState=file;oldState.replace_extension(".old");auto newState=file;newState.replace_extension(".new");
                    const bool instrument=std::string(spec.module)==specs[0].module;
                    auto a=run(old/"modules"/bundle,file,read(oldState),spec,host.get(),instrument);
                    auto b=run(upgraded/bundle,file,read(newState),spec,host.get(),instrument);
                    double paramError=0,renderError=0,peak=0;
                    for(const auto& item:a.params){need(b.params.count(item.first)==1,"missing old parameter");paramError=std::max(paramError,std::abs(item.second-b.params.at(item.first)));}
                    for(const auto& item:b.params)if(!a.params.count(item.first))need(item.second==0.,"new legacy parameter not neutral");
                    need(a.audio.size()==b.audio.size()&&!a.audio.empty(),"render extent");
                    for(size_t j=0;j<a.audio.size();++j){renderError=std::max(renderError,std::abs(double(a.audio[j])-b.audio[j]));peak=std::max(peak,std::abs(double(a.audio[j])));}
                    std::cout<<std::setprecision(17)<<"LEGACY_PRESET_CASE "<<spec.module<<" "<<file.filename().string()<<" parameter_error="<<paramError<<" render_error="<<renderError<<" peak="<<peak<<std::endl;
                    need(paramError<1e-9,"controller compatibility");need(renderError<1e-5,"legacy audio compatibility");
                }catch(const std::exception& e){++failures;std::cerr<<"LEGACY_PRESET_FAIL "<<spec.module<<" "<<file.filename().string()<<" "<<e.what()<<std::endl;}
            }
        }
        need(cases==26&&failures==0,"preset compatibility matrix");
        std::cout<<"LEGACY_PRESET_SDK_PASS cases=26 renders=52"<<std::endl;return 0;
    }catch(const std::exception& e){std::cerr<<"LEGACY_PRESET_SDK_FAIL "<<e.what()<<std::endl;return 1;}
}
