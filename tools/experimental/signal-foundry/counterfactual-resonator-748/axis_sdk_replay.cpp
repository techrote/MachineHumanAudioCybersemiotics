// Refs #748. Actual Axis module: spatial oracle, preset import, held-process state witness.
#include "axis_host.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>
#include <thread>
#include <type_traits>
#include <vector>
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace a=mhac::counterfactual::axis;
namespace fs=std::filesystem;
namespace {
void need(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
void ok(tresult v,const char* msg){if(v!=kResultOk)throw std::runtime_error(std::string(msg)+": "+std::to_string(v));}
void point(ParameterChanges& q,unsigned id,int32 offset,double value){int32 qi=0,pi=0;auto* queue=q.addParameterData(a::firstID+id,qi);need(queue!=nullptr,"queue");ok(queue->addPoint(offset,value,pi),"point");}
struct Engine {
    IComponent* c;IAudioProcessor* p;IEditController* e;bool ci=false,ei=false,active=false,running=false;
    Engine(IComponent* component,IAudioProcessor* processor,IEditController* edit):c(component),p(processor),e(edit){}
    void init(HostApplication* host){ok(c->initialize(host),"init component");ci=true;ok(e->initialize(host),"init controller");ei=true;}
    ~Engine(){if(running)p->setProcessing(false);if(active)c->setActive(false);if(ei)e->terminate();if(ci)c->terminate();}
    a::State save(){MemoryStream s;ok(c->getState(&s),"getState");a::State b{};need(s.getSize()==TSize(b.size()),"state size");std::memcpy(b.data(),s.getData(),b.size());return b;}
    void restore(a::State b){MemoryStream s(b.data(),TSize(b.size()));ok(c->setState(&s),"setState");need(save()==b,"restore readback");}
    void prepare(unsigned rate,unsigned block,int channels,int format){
        need(c->getBusCount(kAudio,kInput)==1&&c->getBusCount(kAudio,kOutput)==1,"bus count");
        SpeakerArrangement arr=channels==1?SpeakerArr::kMono:SpeakerArr::kStereo;
        ok(p->setBusArrangements(&arr,1,&arr,1),"arrangement");ok(c->activateBus(kAudio,kInput,0,true),"input");ok(c->activateBus(kAudio,kOutput,0,true),"output");
        need(p->canProcessSampleSize(format)==kResultTrue,"sample format");
        ProcessSetup s{kRealtime,format,int32(block),double(rate)};ok(p->setupProcessing(s),"setup");
        ok(c->setActive(true),"active");active=true;ok(p->setProcessing(true),"start");running=true;
        need(p->getLatencySamples()==0&&p->getTailSamples()==kInfiniteTail,"latency/tail");
    }
};
template<class F> void instance(const VST3::Hosting::PluginFactory& factory,const VST3::Hosting::ClassInfo& info,HostApplication* host,F fn){
    auto c=factory.createInstance<IComponent>(info.ID());need(bool(c),"component");
    FUnknownPtr<IAudioProcessor> p(c.get());need(p.getInterface()!=nullptr,"processor");
    TUID cid{};ok(c->getControllerClassId(cid),"controller id");IPtr<IEditController> e;
    for(const auto& k:factory.classInfos())if(std::memcmp(k.ID().data(),cid,16)==0)e=factory.createInstance<IEditController>(k.ID());
    need(bool(e),"controller");Engine eng(c.get(),p.getInterface(),e.get());eng.init(host);fn(eng);
}
template<class T> void render(Engine& eng,a::Config cfg,unsigned rate,unsigned block,int channels,unsigned mode){
    const auto state=a::encode(cfg);need(eng.save()==state,"initial state");
    eng.prepare(rate,block,channels,std::is_same_v<T,float>?kSample32:kSample64);
    a::Host native;need(native.request(state)&&native.prepare(rate),"native setup");native.reset();
    ParameterChanges params{int32(a::Count)};std::vector<T> l(block),r(block),ol(block),orr(block);
    T* inPtr[]={l.data(),r.data()};T* outPtr[]={ol.data(),orr.data()};
    AudioBusBuffers in{},out{};in.numChannels=out.numChannels=channels;
    if constexpr(std::is_same_v<T,float>){in.channelBuffers32=inPtr;out.channelBuffers32=outPtr;}else{in.channelBuffers64=inPtr;out.channelBuffers64=outPtr;}
    ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=std::is_same_v<T,float>?kSample32:kSample64;d.numInputs=d.numOutputs=1;d.inputs=&in;d.outputs=&out;d.inputParameterChanges=&params;
    double energy=0;bool paused=false;
    for(unsigned pos=0;pos<2*rate;pos+=block){
        // Pause after excitation and before erasure; the native oracle is not reset.
        // Existing sample-exact comparisons therefore also witness retained live memory.
        if(!paused&&pos>=3*rate/4){
            const auto before=eng.save();
            ok(eng.p->setProcessing(false),"pause");eng.running=false;
            need(eng.save()==before,"pause configuration");
            ok(eng.p->setProcessing(true),"resume");eng.running=true;
            need(eng.save()==before,"resume configuration");paused=true;
        }
        const unsigned n=std::min(block,2*rate-pos);d.numSamples=int32(n);params.clearQueue();in.silenceFlags=0;out.silenceFlags=0;
        for(unsigned i=0;i<n;++i){const unsigned t=pos+i;
            const double m=t<rate/2?.45*std::sin(6.283185307179586*220*t/rate):0,s=t<rate/2?.45*std::sin(6.283185307179586*330*t/rate):0;
            l[i]=T(m+s);r[i]=channels==1?l[i]:T(m-s);ol[i]=orr[i]=T(9);
            if(t==rate||t==rate+1){if(mode&1)point(params,a::EraseMid,int32(i),t==rate?1.:0.);if(mode&2)point(params,a::EraseSide,int32(i),t==rate?1.:0.);}
        }
        for(int k=0;k<channels;++k)if(std::all_of(inPtr[k],inPtr[k]+n,[](T x){return x==0;}))in.silenceFlags|=uint64(1)<<k;
        ok(eng.p->process(d),"process");native.begin();uint64 mask=(uint64(1)<<channels)-1;
        for(unsigned i=0;i<n;++i){unsigned t=pos+i;
            if(t==rate||t==rate+1){if(mode&1)native.parameter(a::EraseMid,t==rate?1.:0.);if(mode&2)native.parameter(a::EraseSide,t==rate?1.:0.);}
            T x=l[i],y=r[i];native.frame(x,y);
            for(int k=0;k<channels;++k){const T v=outPtr[k][i],expected=k==0?x:y;
                need(std::isfinite(v)&&std::abs(v)<=T(1),"bounds");need(v==expected,"native/module sample mismatch");if(v!=0)mask&=~(uint64(1)<<k);energy+=double(v)*double(v);
            }
        }native.end();need(out.silenceFlags==mask,"silence flags");
    }
    need(paused,"pause/resume witness");need(energy>0,"nonzero render");need(eng.save()==state&&native.save()==state,"final state/pulse omission");
}
struct HeldChanges final:ParameterChanges {
    std::atomic<bool> entered{false},proceed{false};
    HeldChanges():ParameterChanges(int32(a::Count)){}
    int32 PLUGIN_API getParameterCount() override {
        entered.store(true);while(!proceed.load())std::this_thread::yield();return ParameterChanges::getParameterCount();
    }
};
void overlap(Engine& eng){
    a::Config A,B,C;A.wet=100;B.wet=900;C.wet=300;auto D=B;D.wet=600;
    auto pa=a::encode(A),pb=a::encode(B),pc=a::encode(C),pd=a::encode(D);
    eng.restore(pa);eng.prepare(48000,257,2,kSample32);
    float l=.1f,r=-.2f,ol=0,orr=0;float* ip[]={&l,&r};float* op[]={&ol,&orr};
    AudioBusBuffers in{},out{};in.numChannels=out.numChannels=2;in.channelBuffers32=ip;out.channelBuffers32=op;
    ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;d.numSamples=1;d.numInputs=d.numOutputs=1;d.inputs=&in;d.outputs=&out;
    for(unsigned i=0;i<48;++i){
        d.inputParameterChanges=nullptr;eng.restore(pa);ok(eng.p->process(d),"admit A");eng.restore(pb);
        HeldChanges q;point(q,a::Wet,0,.6);d.inputParameterChanges=&q;std::atomic<bool> done{false};tresult result=kResultFalse;
        std::thread worker([&]{result=eng.p->process(d);done.store(true);});
        while(!q.entered.load()&&!done.load())std::this_thread::yield();
        bool witnessed=q.entered.load();bool visible=false;
        try{if(witnessed){visible=eng.save()==pb;if(i%3==1)eng.restore(pc);if(i%3==2)eng.restore(pb);}}
        catch(...){q.proceed.store(true);worker.join();throw;}
        q.proceed.store(true);worker.join();need(witnessed&&visible,"in-flight restore visibility");ok(result,"held process");
        const auto expected=i%3==0?pd:(i%3==1?pc:pb);need(eng.save()==expected,"completion precedence");
        d.inputParameterChanges=nullptr;ok(eng.p->process(d),"next admission");need(eng.save()==expected,"next restore visibility");
    }
    std::cout<<"AXIS_SDK_RESTORE_PASS cases=48\n";
}
a::Config import(Engine& eng,const fs::path& path,const FUID& cid){
    std::ifstream f(path,std::ios::binary);need(bool(f),"preset open");std::vector<unsigned char> b((std::istreambuf_iterator<char>(f)),std::istreambuf_iterator<char>());
    need(b.size()==88,"preset extent");a::State s{};std::copy_n(b.begin()+48,12,s.begin());a::Config cfg;need(a::decode(s,cfg),"preset AX01");
    MemoryStream stream(b.data(),TSize(b.size()));need(PresetFile::loadPreset(&stream,cid,eng.c,eng.e),"SDK preset load");need(eng.save()==s,"preset readback");
    need(eng.e->getParameterCount()==int32(a::Count),"parameter count");
    for(unsigned i=0;i<a::Count;++i){ParameterInfo pi{};ok(eng.e->getParameterInfo(int32(i),pi),"parameter info");need(pi.id==a::firstID+i,"parameter id");need(std::abs(eng.e->getParamNormalized(pi.id)-a::normalized(cfg,i))<1e-12,"controller state");}
    FUID wrong;need(wrong.fromString("978B5FAF16CD4A7C826BA2A7026566DC"),"wrong CID");MemoryStream invalid(b.data(),TSize(b.size()));need(!PresetFile::loadPreset(&invalid,wrong,eng.c,eng.e)&&eng.save()==s,"wrong class rejection");
    return cfg;
}
}
int main(int argc,char** argv){try{
    need(argc==3,"usage: axis_sdk_replay bundle preset-dir");auto host=owned(new HostApplication);std::string err;auto module=VST3::Hosting::Module::create(argv[1],err);if(!module)throw std::runtime_error(err);
    const auto& factory=module->getFactory();factory.setHostContext(host.get());FUID cid;need(cid.fromString("BA382D3588BA4CE49F2AC29CE1ADEF4E"),"CID");
    unsigned count=0,presets=0,factories=0;
    for(const auto& info:factory.classInfos())if(info.category()==kVstAudioEffectClass){
        ++factories;need(info.name()=="MHAC Axis Memory"&&info.version()=="0.1.0"&&std::memcmp(info.ID().data(),cid.toTUID(),16)==0,"factory identity");
        for(unsigned rate:{44100u,48000u,96000u})for(unsigned block:{257u,1024u})for(int channels:{1,2})for(unsigned mode=0;mode<4;++mode){
            a::Config cfg;cfg.wet=1000;
            instance(factory,info,host.get(),[&](Engine& e){e.restore(a::encode(cfg));render<float>(e,cfg,rate,block,channels,mode);});
            instance(factory,info,host.get(),[&](Engine& e){e.restore(a::encode(cfg));render<double>(e,cfg,rate,block,channels,mode);});
            count+=2;std::cout<<"AXIS_SDK_PAIR rate="<<rate<<" block="<<block<<" channels="<<channels<<" mode="<<mode<<'\n';
        }
        std::vector<fs::path> files;for(const auto& f:fs::directory_iterator(argv[2]))if(f.path().extension()==".vstpreset")files.push_back(f.path());std::sort(files.begin(),files.end());need(files.size()==6,"preset inventory");
        for(const auto& f:files){instance(factory,info,host.get(),[&](Engine& e){auto cfg=import(e,f,cid);render<float>(e,cfg,48000,257,2,0);});++presets;std::cout<<"AXIS_SDK_PRESET "<<f.filename().string()<<'\n';}
        instance(factory,info,host.get(),[](Engine& e){overlap(e);});
    }
    need(factories==1&&count==96&&presets==6,"matrix completeness");std::cout<<"AXIS_SDK_PASS renders=96 presets=6 restore=48\n";return 0;
}catch(const std::exception& e){std::cerr<<"AXIS_SDK_FAIL "<<e.what()<<'\n';return 1;}}
