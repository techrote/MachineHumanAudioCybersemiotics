// Refs #622: actual SDK event/automation and optional stem replay of Borrowed Rooms.
#include "borrowed_score.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <cstring>
#include <iomanip>
#include <iostream>
#include <type_traits>
#include <atomic>
#include <thread>
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
void ok(tresult r,const char* stage){if(r!=kResultOk)throw std::runtime_error(std::string(stage)+" code="+std::to_string(r));}
struct Life {
    IComponent* c; IAudioProcessor* p; bool initialized=false,active=false,running=false;
    ~Life(){if(running)p->setProcessing(false);if(active)c->setActive(false);if(initialized)c->terminate();}
    void finish(){ok(p->setProcessing(false),"stop");running=false;ok(c->setActive(false),"deactivate");active=false;ok(c->terminate(),"terminate");initialized=false;}
};
void point(ParameterChanges& params,ParamID id,int offset,double value){
    int32 qi=0,pi=0;auto* q=params.addParameterData(id,qi);
    borrowed::check(q!=nullptr,"parameter queue");ok(q->addPoint(offset,value,pi),"parameter point");
}
void note(EventList& list,const borrowed::Event& v,int pos){
    const auto& n=borrowed::score[v.note]; Steinberg::Vst::Event e{};
    e.busIndex=0;e.sampleOffset=v.at-pos;
    if(v.type==1){e.type=Steinberg::Vst::Event::kNoteOnEvent;e.noteOn.channel=0;e.noteOn.pitch=int16(n.pitch);e.noteOn.noteId=int32(v.note)+1;e.noteOn.velocity=float(n.velocity/127.);}
    else if(v.type==3||v.type==4){e.type=Steinberg::Vst::Event::kPolyPressureEvent;e.polyPressure.channel=0;e.polyPressure.pitch=int16(n.pitch);e.polyPressure.noteId=int32(v.note)+1;e.polyPressure.pressure=v.type==3?1.f:0.f;}
    else{e.type=Steinberg::Vst::Event::kNoteOffEvent;e.noteOff.channel=0;e.noteOff.pitch=int16(n.pitch);e.noteOff.noteId=int32(v.note)+1;}
    ok(list.addEvent(e),"note event");
}
using Sample=std::array<double,4>;
using Audio=std::vector<Sample>;
template<class T> Audio replay(const VST3::Hosting::Module::Ptr& module,HostApplication* host,int rate,int block,bool stereo,bool baseline,bool pressure,const std::vector<guest::Frame>& ref,bool narrow=false){
    using borrowed::check;
    const auto& factory=module->getFactory();factory.setHostContext(host);
    for(const auto& info:factory.classInfos()){
        if(info.category()!=kVstAudioEffectClass)continue;
        check(info.name()=="MHAC Guest Organ"&&info.version()=="0.4.0","factory identity");
        auto c=factory.createInstance<IComponent>(info.ID());check(bool(c),"component");
        FUnknownPtr<IAudioProcessor> proc(c.get());check(proc.getInterface()!=nullptr,"processor");
        Life life{c.get(),proc.getInterface()};
        ok(c->initialize(host),"initialize");life.initialized=true;
        check(c->getBusCount(kAudio,kInput)==0&&c->getBusCount(kAudio,kOutput)==3&&c->getBusCount(kEvent,kInput)==1,"bus count");
        for(int i=1;i<3;++i){BusInfo bi{};ok(c->getBusInfo(kAudio,kOutput,i,bi),"stem info");check(bi.busType==kAux&&!(bi.flags&BusInfo::kDefaultActive),"stem contract");}
        SpeakerArrangement arr[]={stereo?SpeakerArr::kStereo:SpeakerArr::kMono,SpeakerArr::kMono,SpeakerArr::kMono};
        ok(proc->setBusArrangements(nullptr,0,arr,3),"arrangements");
        ok(c->activateBus(kEvent,kInput,0,true),"events active");
        for(int i=0;i<3;++i)ok(c->activateBus(kAudio,kOutput,i,i==0||stereo),"output activation");
        constexpr int fmt=std::is_same_v<T,float>?kSample32:kSample64;
        check(proc->canProcessSampleSize(fmt)==kResultTrue,"sample format");
        ProcessSetup setup{kRealtime,fmt,block,double(rate)};
        ok(proc->setupProcessing(setup),"setup");ok(c->setActive(true),"activate");life.active=true;
        ok(proc->setProcessing(true),"start");life.running=true;
        check(proc->getLatencySamples()==0,"latency");
        const int total=borrowed::sample(borrowed::duration,rate);
        check(ref.size()==size_t(total),"reference length");
        Audio result(static_cast<size_t>(total));
        std::array<std::vector<T>,4> buffers;for(auto& v:buffers)v.resize(size_t(block));
        T* main[]={buffers[0].data(),buffers[1].data()};T* base[]={stereo?buffers[2].data():nullptr};T* counter[]={stereo?buffers[3].data():nullptr};
        AudioBusBuffers outs[3]{};outs[0].numChannels=stereo?2:1;outs[1].numChannels=outs[2].numChannels=narrow?0:1;
        if constexpr(std::is_same_v<T,float>){outs[0].channelBuffers32=main;outs[1].channelBuffers32=narrow?nullptr:base;outs[2].channelBuffers32=narrow?nullptr:counter;}
        else{outs[0].channelBuffers64=main;outs[1].channelBuffers64=narrow?nullptr:base;outs[2].channelBuffers64=narrow?nullptr:counter;}
        ParameterChanges params(11);EventList events(16);
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=fmt;d.numOutputs=3;d.outputs=outs;d.inputEvents=&events;d.inputParameterChanges=&params;
        const auto scoreEvents=borrowed::events(rate,pressure);size_t next=0;unsigned points=0,notes=0,pressures=0;
        double err=0;
        for(int pos=0;pos<total;pos+=block){
            const int n=std::min(block,total-pos);d.numSamples=n;params.clearQueue();events.clear();
            while(next<scoreEvents.size()&&scoreEvents[next].at<pos+n){
                const auto v=scoreEvents[next++];check(v.at>=pos,"event offset");
                if(v.type==0){const auto patch=borrowed::params(borrowed::score[v.note],baseline);for(unsigned k=0;k<patch.size();++k){point(params,1200+k,v.at-pos,patch[k]);++points;}}
                else{note(events,v,pos);if(v.type==3||v.type==4)++pressures;else ++notes;}
            }
            for(auto& v:buffers)std::fill_n(v.data(),n,T(9));
            for(auto& out:outs)out.silenceFlags=0;
            ok(proc->process(d),"process");
            std::array<uint64,3> flags{stereo?3u:1u,narrow?0u:1u,narrow?0u:1u};
            for(int j=0;j<n;++j){
                const auto f=ref[size_t(pos+j)];
                const Sample expected=stereo?Sample{f.left,f.right,f.base,f.counter}:Sample{(f.left+f.right)*.5,0,0,0};
                Sample actual{double(buffers[0][j]),0,0,0};
                if(stereo){actual[1]=double(buffers[1][j]);actual[2]=double(buffers[2][j]);actual[3]=double(buffers[3][j]);}
                for(unsigned k=0;k<4;++k){check(std::isfinite(actual[k])&&std::abs(actual[k])<=.52,"finite/bound");err=std::max(err,std::abs(actual[k]-double(T(expected[k]))));}
                if(actual[0]!=0)flags[0]&=~uint64(1);
                if(actual[1]!=0)flags[0]&=~uint64(2);
                if(actual[2]!=0)flags[1]=0;
                if(actual[3]!=0)flags[2]=0;
                if(pos+j>=total-rate/20)check(actual==Sample{},"tail silence");
                result[size_t(pos+j)]=actual;
            }
            for(unsigned i=0;i<3;++i)check(outs[i].silenceFlags==flags[i],"silence flags");
        }
        check(points==66&&notes==12&&pressures==(pressure?4u:0u)&&next==scoreEvents.size(),"complete score admission");
        // SDK note velocities are float, native reference uses double; allow only sub-PCM error.
        check(err<2e-7,"native reference disagreement");
        MemoryStream state;ok(c->getState(&state),"get state");
        const auto expectedState=guest::control::encode(borrowed::params(borrowed::score.back(),baseline));
        check(state.getSize()==TSize(expectedState.size())&&std::memcmp(state.getData(),expectedState.data(),expectedState.size())==0,"GO03 last patch");
        life.finish();return result;
    }
    throw std::runtime_error("no audio factory");
}
template<class T> void matrix(const VST3::Hosting::Module::Ptr& module,HostApplication* host,int rate,unsigned& cases){
    for(bool stereo:{false,true})for(int scenario:{0,1,2}){
        const bool baseline=scenario==0,pressure=scenario==2;
        const auto ref=borrowed::render(rate,257,baseline,false,pressure);
        auto a=replay<T>(module,host,rate,257,stereo,baseline,pressure,ref);
        auto b=replay<T>(module,host,rate,1024,stereo,baseline,pressure,ref);
        borrowed::check(a==b,"partition comparison");
        if(!stereo&&pressure){
            auto n1=replay<T>(module,host,rate,257,false,baseline,pressure,ref,true);
            auto n2=replay<T>(module,host,rate,1024,false,baseline,pressure,ref,true);
            borrowed::check(n1==a&&n2==b,"inactive aux zero-channel profile");
            std::cout<<"GUEST_NARROW_AUX_PASS rate="<<rate<<" bits="<<sizeof(T)*8<<" renders=2"<<std::endl;
        }
        std::cout<<"BORROWED_SDK_CASE rate="<<rate<<" bits="<<sizeof(T)*8<<" stereo="<<stereo<<" baseline="<<baseline<<" pressure="<<pressure<<" frames="<<a.size()<<std::endl;
        ++cases;
    }
}
struct HeldChanges final:ParameterChanges {
    std::atomic<bool> entered{false},proceed{false};
    HeldChanges():ParameterChanges(11){}
    int32 PLUGIN_API getParameterCount() override {
        entered.store(true);while(!proceed.load())std::this_thread::yield();
        return ParameterChanges::getParameterCount();
    }
};
void restore(IComponent* c,const guest::control::Params& patch){
    auto bytes=guest::control::encode(patch);
    MemoryStream stream(bytes.data(),TSize(bytes.size()));ok(c->setState(&stream),"restore");
}
guest::control::State save(IComponent* c){
    MemoryStream stream;ok(c->getState(&stream),"save");guest::control::State bytes{};
    borrowed::check(stream.getSize()==TSize(bytes.size()),"state size");
    std::memcpy(bytes.data(),stream.getData(),bytes.size());return bytes;
}
void overlap(const VST3::Hosting::Module::Ptr& module,HostApplication* host){
    using borrowed::check;using guest::control::encode;
    const auto& factory=module->getFactory();factory.setHostContext(host);
    for(const auto& info:factory.classInfos()){
        if(info.category()!=kVstAudioEffectClass)continue;
        auto c=factory.createInstance<IComponent>(info.ID());check(bool(c),"component");
        FUnknownPtr<IAudioProcessor> proc(c.get());check(proc.getInterface()!=nullptr,"processor");
        Life life{c.get(),proc.getInterface()};ok(c->initialize(host),"initialize");life.initialized=true;
        auto A=guest::control::defaults,B=A,C=A,D=A;A[5]=.25;B[5]=.75;C[5]=.125;D=B;D[5]=.5;
        restore(c.get(),B);check(save(c.get())==encode(B),"stopped restore readback");
        ProcessSetup setup{kRealtime,kSample32,257,48000.};
        ok(proc->setupProcessing(setup),"setup");ok(c->setActive(true),"activate");life.active=true;
        ok(proc->setProcessing(true),"start");life.running=true;
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample32;d.numSamples=1;
        for(unsigned i=0;i<48;++i){
            d.inputParameterChanges=nullptr;restore(c.get(),A);ok(proc->process(d),"admit A");restore(c.get(),B);
            HeldChanges q;point(q,1205,0,.5);d.inputParameterChanges=&q;
            std::atomic<bool> done{false};tresult result=kResultFalse;
            std::thread worker([&]{result=proc->process(d);done.store(true);});
            while(!q.entered.load()&&!done.load())std::this_thread::yield();
            const bool witnessed=q.entered.load();bool visible=false;
            try{if(witnessed){visible=save(c.get())==encode(B);if(i%3==1)restore(c.get(),C);if(i%3==2)restore(c.get(),B);}}
            catch(...){q.proceed.store(true);worker.join();throw;}
            q.proceed.store(true);worker.join();check(witnessed&&visible,"held restore visibility");ok(result,"held process");
            const auto expected=i%3==0?D:i%3==1?C:B;check(save(c.get())==encode(expected),"completion precedence");
            d.inputParameterChanges=nullptr;ok(proc->process(d),"next admission");check(save(c.get())==encode(expected),"next restore");
        }
        life.finish();std::cout<<"GUEST_SDK_RESTORE_PASS cases=48"<<std::endl;return;
    }
    throw std::runtime_error("no audio factory");
}
}
int main(int argc,char** argv){
    try{
        borrowed::check(argc==2,"usage: guest_borrowed_sdk <bundle>");
        std::string error;auto module=VST3::Hosting::Module::create(argv[1],error);if(!module)throw std::runtime_error(error);
        auto host=owned(new HostApplication);unsigned cases=0;
        for(int rate:{44100,48000,96000}){matrix<float>(module,host.get(),rate,cases);matrix<double>(module,host.get(),rate,cases);}
        borrowed::check(cases==36,"case count");overlap(module,host.get());
        std::cout<<"BORROWED_SDK_PASS cases=36 renders=72"<<std::endl;return 0;
    }catch(const std::exception& e){std::cerr<<"BORROWED_SDK_FAIL "<<e.what()<<std::endl;return 1;}
}
