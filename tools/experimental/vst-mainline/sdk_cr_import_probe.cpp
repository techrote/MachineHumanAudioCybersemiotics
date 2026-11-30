// Exact distribution VST3 preset import witness, using SDK 3.8.0 PresetFile.
// No DSP or controller substitutes; actual Windows component/controller classes.
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <array>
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
namespace {
using Bytes=std::vector<std::uint8_t>;
const FUID cid(0xFBC2EF81,0xCA534C7A,0x8B3BC61D,0x9929C901);
const VST3::UID pid(0xFBC2EF81,0xCA534C7A,0x8B3BC61D,0x9929C901);
const VST3::UID eid(0xA1C27808,0x16014C3A,0x8AC0E00B,0x6D775BD5);
void require(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
void ok(tresult r,const char* msg){require(r==kResultOk,msg);}
Bytes save(IComponent* c){
    MemoryStream s;ok(c->getState(&s),"getState");
    require(s.getSize()==12||s.getSize()==14,"component state size");
    auto* b=reinterpret_cast<const std::uint8_t*>(s.getData());
    return Bytes(b,b+s.getSize());
}
unsigned u16(const Bytes& b,size_t i){return unsigned(b.at(i))|(unsigned(b.at(i+1))<<8);}
void put16(Bytes& b,size_t i,unsigned v){b.at(i)=std::uint8_t(v);b.at(i+1)=std::uint8_t(v>>8);}
using Values=std::array<double,8>;
Values values(const Bytes& b){
    return {double(u16(b,4)-40)/5960.,u16(b,6)/1000.,u16(b,8)/1000.,
        b.at(10)/2.,double(b.at(11)&1),double((b.at(11)>>1)&1),0.,
        b.size()==14?u16(b,12)/1000.:0.};
}
void checkController(IEditController* c,const Values& expected){
    for(unsigned i=0;i<8;++i){
        const auto got=c->getParamNormalized(1900+i);
        require(std::isfinite(got)&&std::abs(got-expected[i])<=2e-6,"controller normalized readback");
    }
}
struct Instance {
    IPtr<IComponent> component;
    IPtr<IEditController> controller;
    FUnknownPtr<IAudioProcessor> proc;
    bool ci=false,ei=false,active=false,processing=false;
    Instance(const VST3::Hosting::PluginFactory& f,HostApplication* h)
        :component(f.createInstance<IComponent>(pid)),controller(f.createInstance<IEditController>(eid)),proc(component.get()){
        require(bool(component)&&bool(controller)&&proc.getInterface(),"component/controller/processor");
        try{
            ok(component->initialize(h),"component initialize");ci=true;
            ok(controller->initialize(h),"controller initialize");ei=true;
            TUID actual{};ok(component->getControllerClassId(actual),"controller CID");
            require(VST3::UID(actual)==eid,"controller identity");
            require(controller->getParameterCount()==8,"parameter count");
            for(int i=0;i<8;++i){ParameterInfo p{};ok(controller->getParameterInfo(i,p),"parameter info");require(p.id==1900+unsigned(i),"parameter ID");}
            SpeakerArrangement in=SpeakerArr::kStereo,out=SpeakerArr::kStereo;
            ok(proc->setBusArrangements(&in,1,&out,1),"stereo negotiate");
            ok(component->activateBus(kAudio,kInput,0,true),"input bus");
            ok(component->activateBus(kAudio,kOutput,0,true),"output bus");
            ProcessSetup setup{kRealtime,kSample32,128,48000.};
            ok(proc->setupProcessing(setup),"setup");ok(component->setActive(true),"active");active=true;
            auto rc=proc->setProcessing(true);
            // Exact CR adapter inherits SDK AudioEffect's optional no-op.
            require(rc==kResultOk||rc==kNotImplemented,"start processing");processing=true;
        }catch(...){cleanup();throw;}
    }
    void cleanup(){
        if(processing){proc->setProcessing(false);processing=false;}
        if(active){component->setActive(false);active=false;}
        if(ei){controller->terminate();ei=false;}
        if(ci){component->terminate();ci=false;}
    }
    ~Instance(){cleanup();}
    void seed(Bytes b){
        MemoryStream a(b.data(),TSize(b.size())),s(b.data(),TSize(b.size()));
        ok(component->setState(&a),"seed component");
        ok(controller->setComponentState(&s),"seed controller");
        require(save(component.get())==b,"seed state");
        checkController(controller.get(),values(b));
        ok(controller->setParamNormalized(1906,1.),"seed pulse");
        require(controller->getParamNormalized(1906)==1.,"seed pulse readback");
    }
    bool importMemory(Bytes b){
        MemoryStream s(b.data(),TSize(b.size()));
        return PresetFile::loadPreset(&s,cid,component.get(),controller.get());
    }
    void importFile(const std::filesystem::path& p,const Bytes& expected){
        auto stream=owned(FileStream::open(p.string().c_str(),"rb"));
        require(bool(stream),"open actual preset file");
        require(PresetFile::loadPreset(stream.get(),cid,component.get(),controller.get()),"SDK file import");
        require(save(component.get())==expected,"immediate component readback");
        checkController(controller.get(),values(expected));
    }
    std::vector<float> render(const Bytes& expected){
        std::vector<float> result;
        constexpr int n=128;
        float l[n],r[n],ol[n],orr[n];float* in[]={l,r};float* out[]={ol,orr};
        AudioBusBuffers ib{},ob{};ib.numChannels=ob.numChannels=2;ib.channelBuffers32=in;ob.channelBuffers32=out;
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;d.numSamples=n;
        d.numInputs=d.numOutputs=1;d.inputs=&ib;d.outputs=&ob;
        for(int block=0;block<8;++block){
            for(int i=0;i<n;++i){
                const double t=(block*n+i)/48000.;
                l[i]=float(.08*std::sin(1382.30076758*t));r[i]=float(.06*std::sin(1991.76974238*t));
                ol[i]=orr[i]=0.f;
            }
            ib.silenceFlags=ob.silenceFlags=0;ok(proc->process(d),"render");
            for(int i=0;i<n;++i){
                require(std::isfinite(ol[i])&&std::isfinite(orr[i])&&std::abs(ol[i])<=8.f&&std::abs(orr[i])<=8.f,"render bounds");
                result.push_back(ol[i]);result.push_back(orr[i]);
            }
        }
        require(save(component.get())==expected,"post-render component state");
        return result;
    }
};
void run(const VST3::Hosting::PluginFactory& f,HostApplication* host,const std::filesystem::path& file){
    std::ifstream input(file,std::ios::binary);
    require(bool(input),"read file");
    Bytes raw(88);input.read(reinterpret_cast<char*>(raw.data()),88);
    require(input.gcount()==88&&input.peek()==std::char_traits<char>::eof(),"canonical preset size");
    require(std::string(raw.begin(),raw.begin()+4)=="VST3"&&
        std::string(raw.begin()+8,raw.begin()+40)=="FBC2EF81CA534C7A8B3BC61D9929C901"&&
        raw[40]==60&&std::string(raw.begin()+60,raw.begin()+64)=="List"&&
        raw[64]==1&&std::string(raw.begin()+68,raw.begin()+72)=="Comp"&&raw[72]==48&&raw[80]==12,
        "canonical preset layout");
    const Bytes expected(raw.begin()+48,raw.begin()+60);
    require(std::string(expected.begin(),expected.begin()+4)=="CR01","CR01 state");
    Bytes seed=expected;seed.resize(14);seed[3]='2';
    put16(seed,4,u16(expected,4)==6000?40:6000);
    put16(seed,6,u16(expected,6)==0?1000:0);
    put16(seed,8,u16(expected,8)==0?1000:0);
    seed[10]=(expected[10]+1)%3;seed[11]=expected[11]^3;put16(seed,12,750);
    Instance edited(f,host);edited.seed(seed);
    auto wrong=raw;wrong[8]='0';
    require(!edited.importMemory(wrong),"wrong class accepted");
    require(save(edited.component.get())==seed,"wrong class changed component");
    auto seedControls=values(seed);seedControls[6]=1.;checkController(edited.controller.get(),seedControls);
    auto shortState=raw;shortState[80]=11;
    require(!edited.importMemory(shortState),"truncated component accepted");
    require(save(edited.component.get())==seed,"truncated component changed state");
    checkController(edited.controller.get(),seedControls);
    edited.importFile(file,expected);
    Instance fresh(f,host);fresh.importFile(file,expected);
    auto a=edited.render(expected),b=fresh.render(expected);
    require(a.size()==b.size()&&a.size()==2048,"render size");
    double delta=0.;for(size_t i=0;i<a.size();++i)delta=std::max(delta,std::abs(double(a[i])-double(b[i])));
    require(delta<=1e-6,"matched import render mismatch");
    std::cout<<"SDK_CR_IMPORT_PASS file="<<file.filename().string()
        <<" component=12 controller=8 negative=2 stereo_frames=1024 delta="<<delta<<std::endl;
}
}
int main(int argc,char** argv){
    try{
        require(argc==3,"usage: mhac_cr_import_probe bundle preset-file");
        auto host=owned(new HostApplication);std::string error;
        auto m=VST3::Hosting::Module::create(argv[1],error);if(!m)throw std::runtime_error(error);
        const auto& f=m->getFactory();f.setHostContext(host.get());
        bool p=false,e=false;
        for(const auto& i:f.classInfos()){
            if(i.ID()==pid&&i.category()==kVstAudioEffectClass)p=true;
            if(i.ID()==eid&&i.category()==kVstComponentControllerClass)e=true;
        }
        require(p&&e,"class inventory");run(f,host.get(),argv[2]);return 0;
    }catch(const std::exception& e){std::cerr<<"SDK_CR_IMPORT_FAIL "<<e.what()<<std::endl;return 1;}
}
