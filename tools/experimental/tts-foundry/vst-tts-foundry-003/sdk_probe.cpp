#include "plugin_state.hpp"
#include "runtime_controls.hpp"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstprocesscontext.h"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include "score_velocity.hpp"
#include "canon_specimens.hpp"
#include <fstream>
#include <iostream>
#include <limits>
#include <iterator>
#include <sstream>
#include <stdexcept>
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
void add_on(EventList& events,int16 pitch,float velocity,int32 id,int32 offset=0,float tuning=0){Event e{};e.type=Event::kNoteOnEvent;e.sampleOffset=offset;e.busIndex=0;e.noteOn.channel=0;e.noteOn.pitch=pitch;e.noteOn.tuning=tuning;e.noteOn.velocity=velocity;e.noteOn.noteId=id;require(events.addEvent(e)==kResultOk,"note on event");}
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
    using namespace mhac::tts::foundry3;
    std::filesystem::create_directories(dir);
    if(first==2300) {
        PluginState<PolyTraits> p{};p.author=poly_preset(2);p.author.generation=100;restore(c,encode_plugin(p));
    } else if(first==2400) {
        PluginState<SemanticTraits> p{};p.author=semantic_preset(1);p.author.generation=100;restore(c,encode_plugin(p));
    } else throw std::runtime_error("unexpected first parameter");
    auto a=capture_specimen(c,proc,false);write_wav(dir/(first==2300?"polyphoneme-module-spoken.wav":"semantic-module-spoken.wav"),a,48000);
    auto b=capture_specimen(c,proc,true);write_wav(dir/(first==2300?"polyphoneme-module-musical.wav":"semantic-module-musical.wav"),b,48000);
    std::ofstream note(dir/(std::string(pluginName)+"-evidence.txt"));
    note<<"Actual SDK-host-loaded module renders, PCM16 audition smoke copies (native float originals separately retained). No human perception claim.\n";
}
void transport_and_dense(IAudioProcessor* proc,ParamID first,double rate,int32 block) {
    std::vector<double> l(static_cast<std::size_t>(block)),r(static_cast<std::size_t>(block));double* ptr[]{l.data(),r.data()};
    AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=ptr;
    ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;d.numOutputs=1;d.outputs=&bus;
    ProcessContext ctx{};ctx.state=ProcessContext::kPlaying|ProcessContext::kTempoValid;ctx.sampleRate=rate;ctx.tempo=240;
    d.processContext=&ctx;
    ParameterChanges changes(4);int32 qi=0,pi=0;
    auto* sync=changes.addParameterData(first+2,qi);require(sync,"sync queue");ok(sync->addPoint(0,1.,pi),"sync point");
    auto* transport=changes.addParameterData(first+3,qi);require(transport,"transport queue");ok(transport->addPoint(0,1.,pi),"transport point");
    auto* gain=changes.addParameterData(first,qi);require(gain,"gain queue");
    for(int32 i=0;i<block;++i)ok(gain->addPoint(i,.5+.4*(i%2),pi),"dense gain point");
    d.inputParameterChanges=&changes;
    double energy=0;
    for(unsigned j=0;j<blocks_for(2048,block);++j) {
        ok(proc->process(d),"64-bit transport render");d.inputParameterChanges=nullptr;ctx.projectTimeSamples+=block;
        for(double v:l){require(std::isfinite(v)&&std::abs(v)<=1,"64-bit bounded audio");energy+=v*v;}
    }
    require(energy>1e-8,"transport start did not sound");
    ctx.projectTimeSamples+=100000;ctx.tempo=80;ok(proc->process(d),"transport seek + tempo change");
    // Explicit valid musical position at the next discontinuity. Measure
    // actual process callbacks under changing block sizes and dense gain points.
    ctx.state|=ProcessContext::kProjectTimeMusicValid;
    ctx.projectTimeSamples=0;ctx.projectTimeMusic=0;
    std::vector<double> times;times.reserve(128);
    double budgetRatio=0;unsigned misses=0;
    for(unsigned j=0;j<128;++j) {
        const int32 count=1+static_cast<int32>((j*37u)%static_cast<unsigned>(block));
        d.numSamples=count;
        ParameterChanges dense(1);auto* g=dense.addParameterData(first,qi);require(g,"performance gain");
        for(int32 i=0;i<count;++i)ok(g->addPoint(i,.65+.2*(i%2),pi),"performance dense point");
        d.inputParameterChanges=&dense;
        const auto t0=std::chrono::steady_clock::now();
        ok(proc->process(d),"irregular actual module process");
        const double us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t0).count();
        const double budget=count*1000000.0/rate;
        times.push_back(us);budgetRatio=std::max(budgetRatio,us/budget);if(us>budget)++misses;
        for(int32 i=0;i<count;++i)require(std::isfinite(l[static_cast<std::size_t>(i)])&&std::isfinite(r[static_cast<std::size_t>(i)]),"irregular finite");
        ctx.projectTimeSamples+=count;ctx.projectTimeMusic+=count*ctx.tempo/(60*rate);
        if(j==63)ctx.tempo=160;
    }
    d.inputParameterChanges=nullptr;d.numSamples=block;
    std::sort(times.begin(),times.end());
    std::cout<<"WORKSHOP_M4_PROCESS_PROFILE "<<first<<" callbacks="<<times.size()<<" p50_us="<<times[64]
             <<" p99_us="<<times[126]<<" max_us="<<times.back()<<" max_budget_ratio="<<budgetRatio<<" misses="<<misses<<"\n";
    if(first==2400) {
        ctx.projectTimeSamples+=static_cast<int64>(rate*1000);ctx.projectTimeMusic=2000;
        ok(proc->process(d),"actual module seek past dialogue");
        require(std::all_of(l.begin(),l.end(),[](double x){return x==0;}),"past-end seek must not restart dialogue");
    }
    ctx.state=ProcessContext::kTempoValid;
    for(unsigned j=0;j<blocks_for(std::uint64_t(proc->getTailSamples())+std::uint64_t(block)*2,block);++j)ok(proc->process(d),"transport stop");
    require(std::all_of(l.begin(),l.end(),[](double v){return v==0;}),"transport stop tail");
}
// Namespace-scope extent avoids MSVC treating a lambda-captured local
// constexpr as a nonconstant std::array template argument.
constexpr std::size_t kRuntimeProbeFrames = 127;
// Actual SDK module comparison, not an oracle based on the production ramp.
void runtime_control_regression(IComponent* c,IAudioProcessor* proc,ParamID first,
                                const mhac::tts::foundry3::Bytes& fixture) {
    using namespace mhac::tts::foundry3;
    constexpr int32 block=static_cast<int32>(kRuntimeProbeFrames);constexpr double rate=48000;
    using Frame=std::array<double,2>;
    const auto begin=[&](const Bytes& state){
        restore(c,state);
        ProcessSetup setup{kRealtime,kSample64,block,rate};
        ok(proc->setupProcessing(setup),"runtime control setup");
        ok(c->setActive(true),"runtime control active");
        ok(proc->setProcessing(true),"runtime control processing");
    };
    const auto end=[&](){
        ok(proc->setProcessing(false),"runtime control stop");
        ok(c->setActive(false),"runtime control deactivate");
    };
    const auto require_raw_gain_zero=[&](){
        if(first==2300){PluginState<PolyTraits> st{};require(decode_plugin(save(c),st)&&st.params[0]==0,"poly saved raw mute");}
        else{PluginState<SemanticTraits> st{};require(decode_plugin(save(c),st)&&st.params[0]==0,"semantic saved raw mute");}
    };
    // Reinitialize identical authored state for baseline, sample-offset mute
    // and zero-frame mute. The oscillator and event sequence are unchanged.
    const auto render_gain=[&](unsigned mode){
        begin(fixture);
        std::vector<Frame> out;out.reserve(block*6);
        std::array<double,kRuntimeProbeFrames> l{},r{};double* buffers[]{l.data(),r.data()};
        AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=buffers;
        EventList events;events.setMaxSize(16);
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;
        d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;
        add_on(events,60,.9f,77);
        for(unsigned b=0;b<6;++b){
            ParameterChanges change(1);
            if(b==2&&mode!=0){
                int32 qi=0,pi=0;auto* g=change.addParameterData(first,qi);require(g,"mute queue");
                ok(g->addPoint(mode==1?17:0,0.,pi),"mute point");
                if(mode==1)d.inputParameterChanges=&change;
                else{
                    ProcessData flush{};flush.processMode=kRealtime;flush.symbolicSampleSize=kSample64;
                    flush.inputParameterChanges=&change;ok(proc->process(flush),"active zero-frame mute");
                    require_raw_gain_zero();
                }
            }
            ok(proc->process(d),"runtime gain render");
            d.inputParameterChanges=nullptr;events.clear();
            for(int32 i=0;i<block;++i)out.push_back({l[static_cast<std::size_t>(i)],r[static_cast<std::size_t>(i)]});
            if(b==2&&mode!=0)require_raw_gain_zero();
        }
        if(mode==0){
            const auto state=save(c);
            for(bool on:{true,false})for(float invalid:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity(),-std::numeric_limits<float>::infinity()}){
                Steinberg::Vst::Event e{};e.type=on?Steinberg::Vst::Event::kNoteOnEvent:Steinberg::Vst::Event::kNoteOffEvent;
                if(on){e.noteOn.channel=0;e.noteOn.pitch=60;e.noteOn.noteId=77;e.noteOn.velocity=.9f;e.noteOn.tuning=invalid;}
                else{e.noteOff.channel=0;e.noteOff.pitch=60;e.noteOff.noteId=77;e.noteOff.velocity=0;e.noteOff.tuning=invalid;}
                ok(events.addEvent(e),"invalid tuning fixture");
                require(proc->process(d)!=kResultOk,"nonfinite tuning accepted");
                require(save(c)==state,"invalid tuning changed saved state");events.clear();
            }
        }
        end();return out;
    };
    const auto baseline=render_gain(0);
    for(unsigned mode:{1u,2u}){
        const auto actual=render_gain(mode);
        const auto event=static_cast<std::size_t>(2*block+(mode==1?17:0));
        double energy=0;
        require(actual.size()==baseline.size(),"gain comparison length");
        for(std::size_t i=0;i<actual.size();++i){
            const double ratio=i<event?1.:std::max(0.,1.-double(i-event+1)/240.);
            for(unsigned ch=0;ch<2;++ch){
                const auto expected=baseline[i][ch]*ratio;
                require(std::isfinite(actual[i][ch])&&std::abs(actual[i][ch]-expected)<=2e-12,"actual five-ms gain shape");
                if(i>=event&&i<event+240)energy+=baseline[i][ch]*baseline[i][ch];
                if(i>=event+239)require(actual[i][ch]==0,"exact mute endpoint");
            }
        }
        require(energy>1e-8,"gain ramp must cover nonzero audio");
    }
    // Same acoustic pitch expressed as an integer note or a cents offset
    // must render identically. Exercise fractional tuning, saturation, and
    // last-note fallback with actual sample-offset host events.
    const auto capture_tuned=[&](int16 pitch,float cents,bool overlap){
        begin(fixture);
        std::array<double,kRuntimeProbeFrames> l{},r{};double* buffers[]{l.data(),r.data()};
        AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=buffers;
        EventList events;events.setMaxSize(16);
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;
        d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;
        std::vector<Frame> out;out.reserve(8*kRuntimeProbeFrames);
        add_on(events,pitch,.9f,77,17,cents);
        double energy=0;
        for(unsigned b=0;b<8;++b){
            if(overlap&&b==2)add_on(events,65,.9f,78,19,-25.f);
            if(overlap&&b==4)add_off(events,65,78,23);
            ok(proc->process(d),"actual tuned note render");events.clear();
            for(std::size_t j=0;j<kRuntimeProbeFrames;++j){
                require(std::isfinite(l[j])&&std::isfinite(r[j])&&std::abs(l[j])<=1.01&&std::abs(r[j])<=1.01,"bounded tuned audio");
                energy+=l[j]*l[j]+r[j]*r[j];out.push_back({l[j],r[j]});
            }
        }
        require(energy>1e-8,"tuning fixture must sound");
        require(save(c)==fixture,"transient note tuning must not change component state");
        end();return out;
    };
    const auto natural=capture_tuned(60,0,false),quarter=capture_tuned(60,50,false);
    require(natural!=quarter,"quarter-tone note did not change audio");
    for(std::size_t i=0;i<17;++i)require(natural[i]==quarter[i],"tuning leaked before note offset");
    require(capture_tuned(60,100,false)==capture_tuned(61,0,false),"positive cents vs equivalent MIDI pitch");
    require(capture_tuned(60,-100,false)==capture_tuned(59,0,false),"negative cents vs equivalent MIDI pitch");
    require(capture_tuned(60,100,true)==capture_tuned(61,0,true),"held-note tuning after overlap/release");
    require(capture_tuned(60,1e30f,false)==capture_tuned(60,1200,false),"finite positive tuning saturation");
    require(capture_tuned(60,-1e30f,false)==capture_tuned(60,-1200,false),"finite negative tuning saturation");
    std::cout<<"FOUNDRY_NOTE_TUNING_PASS "<<first<<" actual cents/offset/held-note/saturation/state\n";
    // Actual SDK per-note pressure: bounded velocity lift with sample-offset
    // attack and release. No pressure is exact original gain. Other IDs do
    // not affect this note; anonymous pressure targets its channel/pitch.
    const auto capture_pressure=[&](unsigned mode){
        begin(fixture);
        std::array<double,kRuntimeProbeFrames> l{},r{};double* buffers[]{l.data(),r.data()};
        AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=buffers;
        EventList events;events.setMaxSize(16);
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;
        d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;
        std::vector<Frame> out;out.reserve(8*kRuntimeProbeFrames);
        add_on(events,60,.5f,77);
        for(unsigned b=0;b<8;++b){
            if(mode&&(b==2||b==5)){
                Steinberg::Vst::Event e{};e.type=Steinberg::Vst::Event::kPolyPressureEvent;e.busIndex=0;
                e.sampleOffset=b==2?17:19;e.polyPressure.channel=0;e.polyPressure.pitch=60;
                e.polyPressure.noteId=mode==2?78:mode==3?-1:77;e.polyPressure.pressure=b==2?1.f:0.f;
                ok(events.addEvent(e),"pressure event");
            }
            ok(proc->process(d),"actual pressure render");events.clear();
            for(std::size_t j=0;j<kRuntimeProbeFrames;++j){
                require(std::isfinite(l[j])&&std::isfinite(r[j])&&std::abs(l[j])<=1.01&&std::abs(r[j])<=1.01,"bounded pressure audio");
                out.push_back({l[j],r[j]});
            }
        }
        require(save(c)==fixture,"transient pressure must not change component state");
        if(mode==0){
            for(float bad:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity(),-.1f,1.1f}){
                Steinberg::Vst::Event e{};e.type=Steinberg::Vst::Event::kPolyPressureEvent;
                e.polyPressure.channel=0;e.polyPressure.pitch=60;e.polyPressure.noteId=77;e.polyPressure.pressure=bad;
                ok(events.addEvent(e),"invalid pressure event");
                require(proc->process(d)!=kResultOk&&save(c)==fixture,"invalid pressure refusal");events.clear();
            }
        }
        end();return out;
    };
    const auto pressureBase=capture_pressure(0),pressureActual=capture_pressure(1);
    require(capture_pressure(2)==pressureBase,"wrong-ID pressure isolation");
    require(capture_pressure(3)==pressureActual,"anonymous channel/pitch pressure");
    const auto rise=2*kRuntimeProbeFrames+17,fall=5*kRuntimeProbeFrames+19;
    double pressureEnergy=0;
    for(std::size_t i=0;i<pressureBase.size();++i){
        const double p=first!=2300||i<rise?0.:i<fall?std::min(1.,double(i-rise+1)/240.):std::max(0.,1.-double(i-fall+1)/240.);
        for(unsigned ch=0;ch<2;++ch){
            require(std::abs(pressureActual[i][ch]-pressureBase[i][ch]*(1+p))<=2e-12,"actual pressure acoustic ramp");
            if(i>=rise&&i<fall)pressureEnergy+=pressureBase[i][ch]*pressureBase[i][ch];
        }
    }
    require(pressureEnergy>1e-8,"pressure fixture must sound");
    std::cout<<"FOUNDRY_POLY_PRESSURE_PASS "<<first<<" actual offset/ramp/identity/state\n";
    Bytes syncFixture;
    if(first==2300){PluginState<PolyTraits> st{};require(decode_plugin(fixture,st),"poly sync fixture");st.params[2]=st.params[3]=1;syncFixture=encode_plugin(st);}
    else{PluginState<SemanticTraits> st{};require(decode_plugin(fixture,st),"semantic sync fixture");st.params[2]=st.params[3]=1;syncFixture=encode_plugin(st);}
    const auto capture_seek=[&](double target,bool warm){
        begin(syncFixture);
        std::array<double,kRuntimeProbeFrames> l{},r{};double* buffers[]{l.data(),r.data()};
        AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=buffers;
        ProcessContext ctx{};ctx.state=ProcessContext::kPlaying|ProcessContext::kTempoValid|ProcessContext::kProjectTimeMusicValid;
        ctx.sampleRate=rate;ctx.tempo=120;
        ProcessData d{};d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;
        d.numOutputs=1;d.outputs=&bus;d.processContext=&ctx;
        if(warm){
            for(unsigned i=0;i<8;++i){
                ok(proc->process(d),"continuous transport before musical seek");
                ctx.projectTimeSamples+=block;ctx.projectTimeMusic+=block*ctx.tempo/(60*rate);
            }
        }
        // A fresh component and a musical-only seek have the same PPQ origin.
        // In the warm case the sample counter has NOT jumped.
        ctx.projectTimeMusic=target;ok(proc->process(d),"musical seek capture");
        std::array<Frame,kRuntimeProbeFrames> result{};
        for(int32 i=0;i<block;++i){
            const auto j=static_cast<std::size_t>(i);
            require(std::isfinite(l[j])&&std::isfinite(r[j]),"finite seek output");result[j]={l[j],r[j]};
        }
        end();return result;
    };
    for(double target:{0.,.25}){
        const auto fresh=capture_seek(target,false),seek=capture_seek(target,true);
        double energy=0;
        for(std::size_t i=0;i<fresh.size();++i)for(unsigned ch=0;ch<2;++ch){
            energy+=fresh[i][ch]*fresh[i][ch];
            require(std::abs(fresh[i][ch]-seek[i][ch])<=2e-12,"musical-only seek vs fresh reference");
        }
        require(energy>1e-12,"seek reference must sound");
    }
    // Invalid and overflowing musical positions must use the existing safe
    // project-zero fallback rather than feed a nonfinite engine cursor.
    const auto zero=capture_seek(0.,false);
    for(double bad:{std::numeric_limits<double>::quiet_NaN(),std::numeric_limits<double>::infinity(),-std::numeric_limits<double>::infinity(),std::numeric_limits<double>::max()}){
        const auto invalid=capture_seek(bad,false);
        require(invalid==zero,"invalid musical position did not fall back to zero");
    }
    std::cout<<"FOUNDRY_RUNTIME_CONTROLS_PASS "<<first<<" actual gain/flush/seek/invalid tuning\n";
}

// Actual loaded module: a sample-offset retrigger on a known sustained vowel,
// followed by a restore published while processing is active and automation
// delivered at a later sample in the adoption block.
void performance_continuity(IComponent* c,IAudioProcessor* proc,ParamID first) {
    using namespace mhac::tts;
    using namespace mhac::tts::foundry3;
    constexpr int32 block=127;constexpr double rate=48000;
    const auto original=save(c);
    Bytes fixture;
    if(first==2300) {
        PluginState<PolyTraits> st{};st.author.count=1;st.author.generation=700;
        auto& lane=st.author.lanes[0];lane.patch=Patch{};lane.delayMs=0;
        lane.phrase=make_phrase_document("a",1,PhrasePlaybackMode::Loop);
        for(unsigned i=0;i<lane.phrase.count;++i)
            require(edit_phone(lane.phrase,i,Phone::A,400,0,0),"actual poly vowel");
        st.params={{.8,0,0,0}};fixture=encode_plugin(st);
    } else {
        PluginState<SemanticTraits> st{};st.author=Scenario{};
        st.author.generation=700;st.author.count=1;st.author.roleCount=1;
        auto& e=st.author.events[0];e.id=1;e.knowledge=Knowledge::Asserted;e.overridePhrase=true;
        e.phrase=make_phrase_document("a");
        for(unsigned i=0;i<e.phrase.count;++i)
            require(edit_phone(e.phrase,i,Phone::A,400,0,0),"actual semantic vowel");
        st.params={{.8,0,0,0}};fixture=encode_plugin(st);
    }
    restore(c,fixture);
    ProcessSetup setup{kRealtime,kSample64,block,rate};ok(proc->setupProcessing(setup),"performance setup");
    ok(c->setActive(true),"performance active");ok(proc->setProcessing(true),"performance processing");
    std::array<double,block> l{},r{};double* buffers[]{l.data(),r.data()};
    AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers64=buffers;
    EventList events;events.setMaxSize(16);ProcessData d{};
    d.processMode=kRealtime;d.symbolicSampleSize=kSample64;d.numSamples=block;d.numOutputs=1;d.outputs=&bus;d.inputEvents=&events;
    add_on(events,60,.9f,17);
    double energy=0;
    for(unsigned j=0;j<8;++j) {
        ok(proc->process(d),"performance sustained vowel");events.clear();
        for(double x:l)energy+=x*x;
    }
    require(energy>1e-8,"performance fixture nonzero");
    add_on(events,72,.9f,17,17);
    ok(proc->process(d),"sample-offset retrigger");events.clear();
    require(l[17]==l[16]&&r[17]==r[16],"actual retrigger boundary discontinuity");
    // Publication and automation intentionally share this adoption block;
    // the completed-block snapshot must contain the later host value.
    restore(c,fixture);
    ParameterChanges change(1);int32 qi=0,pi=0;
    auto* gain=change.addParameterData(first,qi);require(gain,"restore interleave gain");
    ok(gain->addPoint(13,.57,pi),"restore interleave point");
    d.inputParameterChanges=&change;ok(proc->process(d),"active restore plus later automation");d.inputParameterChanges=nullptr;
    require(std::all_of(l.begin(),l.end(),[](double x){return x==0;})&&
            std::all_of(r.begin(),r.end(),[](double x){return x==0;}),"restore is hard silence");
    if(first==2300) {
        PluginState<PolyTraits> st{};require(decode_plugin(save(c),st)&&st.params[0]==.57&&st.author.generation==700,
            "poly completed-block restore snapshot");
    } else {
        PluginState<SemanticTraits> st{};require(decode_plugin(save(c),st)&&st.params[0]==.57&&st.author.generation==700,
            "semantic completed-block restore snapshot");
    }
    ok(proc->setProcessing(false),"performance stop");ok(c->setActive(false),"performance deactivate");
    runtime_control_regression(c,proc,first,fixture);
    restore(c,original);
    std::cout<<"WORKSHOP_M5_CONTINUITY_PASS "<<first<<" sample-offset retrigger; active restore then automation\n";
}
void exercise_session(IComponent* c,IAudioProcessor* proc,ParamID first,double rate,int32 block){
    ProcessSetup setup{kRealtime,kSample32,block,rate};ok(proc->setupProcessing(setup),"setup");ok(c->setActive(true),"active");ok(proc->setProcessing(true),"processing");
    const auto original=save(c);ParameterChanges changes(1);int32 qi=0,pi=0;auto* q=changes.addParameterData(first,qi);require(q,"param queue");ok(q->addPoint(0,.731,pi),"param point");ProcessData flush{};flush.processMode=kRealtime;flush.symbolicSampleSize=kSample32;flush.inputParameterChanges=&changes;ok(proc->process(flush),"flush");const auto changed=save(c);require(changed!=original,"state did not change");restore(c,original);
    EventList events;events.setMaxSize(16);auto restored=render(proc,block,1,events);require(restored.lastPeak==0,"state restoration did not silence engine");require(save(c)==original,"restore roundtrip");reject_restore(c,original);
    auto trailing=original;trailing.push_back(0);
    MemoryStream trailingStream(trailing.data(),TSize(trailing.size()));
    require(c->setState(&trailingStream)!=kResultOk,"FV01 trailing bytes accepted");
    require(save(c)==original,"rejected restore mutated accepted state");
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
// Actual SDK-standard preset containers: authored state is entirely component
// state in FV01, and the controller restores it through setComponentState.
// There is deliberately no fictitious controller-only chunk.
struct ScheduledNote {
    std::uint32_t frame=0;
    unsigned on=0,channel=0,pitch=0,velocity=0,id=0;
};
std::vector<ScheduledNote> load_schedule(const std::filesystem::path& path,std::uint32_t frames) {
    std::ifstream in(path);
    std::string line;
    require(bool(std::getline(in,line))&&line=="frame,on,channel,pitch,velocity,id","session CSV header");
    std::vector<ScheduledNote> result;
    while(std::getline(in,line)) {
        std::replace(line.begin(),line.end(),',',' ');
        std::istringstream fields(line);ScheduledNote e{};
        require(bool(fields>>e.frame>>e.on>>e.channel>>e.pitch>>e.velocity>>e.id),"session CSV fields");
        fields>>std::ws;
        require(fields.eof()&&e.frame<=frames&&e.on<=1&&e.channel<16&&e.pitch<128&&
                e.velocity<128&&e.id>0&&e.id<=1024&&(!e.on||e.velocity>0)&&
                (result.empty()||result.back().frame<=e.frame)&&result.size()<2048,"session CSV bounds/order");
        result.push_back(e);
    }
    require(!result.empty(),"empty session schedule");
    return result;
}
std::vector<ScheduledNote> preset_schedule(bool poly) {
    std::vector<ScheduledNote> result;
    for(unsigned i=0;i<(poly?8u:1u);++i)result.push_back({0,1,i,poly?48+3*i:60,108,i+1});
    for(unsigned i=0;i<(poly?8u:1u);++i)result.push_back({48000*8,0,i,poly?48+3*i:60,0,i+1});
    return result;
}
void raw_u16(std::vector<std::uint8_t>& b,std::uint16_t x){b.push_back(static_cast<std::uint8_t>(x));b.push_back(static_cast<std::uint8_t>(x>>8));}
void raw_u32(std::vector<std::uint8_t>& b,std::uint32_t x){raw_u16(b,static_cast<std::uint16_t>(x));raw_u16(b,static_cast<std::uint16_t>(x>>16));}
void raw_tag(std::vector<std::uint8_t>& b,const char* s){for(unsigned i=0;i<4;++i)b.push_back(static_cast<std::uint8_t>(s[i]));}
std::vector<std::uint8_t> capture_raw_module(IComponent* c,IAudioProcessor* proc,
        const std::vector<ScheduledNote>& notes,std::uint32_t frames,const char* profile="WORKSHOP_M5_RAW_PROFILE frames=") {
    constexpr int32 block=128;constexpr unsigned rate=48000;
    require(frames>0&&frames<=120u*rate,"raw render frame bound");
    std::vector<std::uint8_t> wav;wav.reserve(44u+frames*8u);
    raw_tag(wav,"RIFF");raw_u32(wav,36u+frames*8u);raw_tag(wav,"WAVE");raw_tag(wav,"fmt ");
    raw_u32(wav,16);raw_u16(wav,3);raw_u16(wav,2);raw_u32(wav,rate);raw_u32(wav,rate*8);
    raw_u16(wav,8);raw_u16(wav,32);raw_tag(wav,"data");raw_u32(wav,frames*8u);
    ProcessSetup setup{kRealtime,kSample32,block,static_cast<double>(rate)};
    ok(proc->setupProcessing(setup),"raw module setup");
    ok(c->setActive(true),"raw module active");ok(proc->setProcessing(true),"raw module processing");
    std::array<float,block> l{},r{};float* buffers[]{l.data(),r.data()};
    AudioBusBuffers bus{};bus.numChannels=2;bus.channelBuffers32=buffers;
    EventList events;events.setMaxSize(64);
    ProcessData data{};data.processMode=kRealtime;data.symbolicSampleSize=kSample32;
    data.numOutputs=1;data.outputs=&bus;data.inputEvents=&events;
    std::size_t next=0;double energy=0,peak=0;
    std::vector<double> durations;durations.reserve(frames/static_cast<unsigned>(block)+1);
    unsigned misses=0;double maxBudgetRatio=0;
    for(std::uint32_t frame=0;frame<frames;) {
        const auto n=std::min<std::uint32_t>(block,frames-frame);
        data.numSamples=static_cast<int32>(n);events.clear();l.fill(0);r.fill(0);bus.silenceFlags=0;
        while(next<notes.size()&&notes[next].frame<frame+n) {
            const auto& x=notes[next++];require(x.frame>=frame,"late scheduled event");
            Event e{};e.sampleOffset=static_cast<int32>(x.frame-frame);e.busIndex=0;
            if(x.on) {
                e.type=Event::kNoteOnEvent;e.noteOn.channel=static_cast<int16>(x.channel);
                e.noteOn.pitch=static_cast<int16>(x.pitch);e.noteOn.velocity=mhac::tts::foundry3::historical_score_velocity(x.velocity);
                e.noteOn.noteId=static_cast<int32>(x.id);e.noteOn.tuning=0;
            } else {
                e.type=Event::kNoteOffEvent;e.noteOff.channel=static_cast<int16>(x.channel);
                e.noteOff.pitch=static_cast<int16>(x.pitch);e.noteOff.velocity=0;
                e.noteOff.noteId=static_cast<int32>(x.id);e.noteOff.tuning=0;
            }
            ok(events.addEvent(e),"raw scheduled MIDI event");
        }
        const auto t0=std::chrono::steady_clock::now();
        ok(proc->process(data),"raw actual module render");
        const auto us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t0).count();
        durations.push_back(us);const double budget=n*1000000.0/rate;
        maxBudgetRatio=std::max(maxBudgetRatio,us/budget);if(us>budget)++misses;
        for(unsigned j=0;j<n;++j)for(float sample:{l[j],r[j]}) {
            require(std::isfinite(sample)&&std::abs(sample)<=1.f,"raw module sample bounds");
            peak=std::max(peak,std::abs(static_cast<double>(sample)));energy+=double(sample)*sample;
            std::uint32_t bits=0;std::memcpy(&bits,&sample,sizeof(bits));raw_u32(wav,bits);
        }
        frame+=n;
    }
    while(next<notes.size()&&notes[next].frame==frames&&!notes[next].on)++next;
    require(next==notes.size()&&energy>1e-8&&wav.size()==44u+frames*8u,"complete nontrivial raw module capture");
    ok(proc->setProcessing(false),"raw module stop");ok(c->setActive(false),"raw module deactivate");
    std::cout<<"RAW_STEREO frames="<<frames<<" peak="<<peak<<" rms="<<std::sqrt(energy/(2.*frames))<<"\n";
    std::sort(durations.begin(),durations.end());
    std::cout<<profile<<frames<<" blocks="<<durations.size()
             <<" p50_us="<<durations[durations.size()/2]<<" p99_us="<<durations[durations.size()*99/100]
             <<" max_us="<<durations.back()<<" max_budget_ratio="<<maxBudgetRatio<<" misses="<<misses<<"\n";
    return wav;
}
void write_or_verify_wave(const std::filesystem::path& path,const std::vector<std::uint8_t>& wave,bool create) {
    if(create) {
        std::filesystem::create_directories(path.parent_path());
        std::ofstream out(path,std::ios::binary);
        out.write(reinterpret_cast<const char*>(wave.data()),static_cast<std::streamsize>(wave.size()));
        require(bool(out),"raw module wave write");
    } else {
        require(std::filesystem::file_size(path)==wave.size(),"extracted raw WAV size");
        std::ifstream in(path,std::ios::binary);
        const std::vector<std::uint8_t> expected{std::istreambuf_iterator<char>(in),std::istreambuf_iterator<char>()};
        require(expected==wave,"extracted actual module stereo render differs");
    }
}
void workshop_preset_bank(IComponent* component,IAudioProcessor* proc,IEditController* ctrl,
                          ParamID first,const std::filesystem::path& dir,bool create) {
    using namespace mhac::tts::foundry3;
    const FUID cid=first==2300?FUID(0x83E0A7C1,0xF9B54D62,0xA149EC7D,0x40A3D8B6):
                              FUID(0xC69FD176,0x98464E02,0xB871A2C3,0x5169DF04);
    const FUID wrong=first==2400?FUID(0x83E0A7C1,0xF9B54D62,0xA149EC7D,0x40A3D8B6):
                                FUID(0xC69FD176,0x98464E02,0xB871A2C3,0x5169DF04);
    if(create)std::filesystem::create_directories(dir);
    const auto original=save(component);
    for(unsigned i=0;i<4;++i) {
        const double gain=.71+.04*i;
        Bytes expected;
        if(first==2300) {
            PluginState<PolyTraits> state{};state.author=poly_preset(i+4);
            state.author.generation=100+i;state.params[0]=gain;expected=encode_plugin(state);
        } else {
            PluginState<SemanticTraits> state{};state.author=semantic_preset(i+4);
            state.author.generation=100+i;state.params[0]=gain;expected=encode_plugin(state);
        }
        const std::string name=first==2300?workshopPolyNames[i]:workshopSemanticNames[i];
        const auto path=dir/(name+".vstpreset");
        if(create) {
            restore(component,expected);
            require(save(component)==expected,"actual module state for preset");
            MemoryStream controllerStream(expected.data(),TSize(expected.size()));
            ok(ctrl->setComponentState(&controllerStream),"preset controller initial adoption");
            MemoryStream stream;
            require(PresetFile::savePreset(&stream,cid,component),"SDK preset save");
            require(stream.getSize()>48&&stream.getSize()<131072,"preset bounds");
            std::ofstream out(path,std::ios::binary);
            out.write(reinterpret_cast<const char*>(stream.getData()),static_cast<std::streamsize>(stream.getSize()));
            require(bool(out),"preset write");
        }
        require(std::filesystem::file_size(path)<131072,"preset file bound");
        std::ifstream input(path,std::ios::binary);
        Bytes bytes{std::istreambuf_iterator<char>(input),std::istreambuf_iterator<char>()};
        require(bytes.size()>48,"preset read");
        restore(component,original);
        const auto before=save(component);
        MemoryStream negative(bytes.data(),TSize(bytes.size()));
        require(!PresetFile::loadPreset(&negative,wrong,component,ctrl)&&save(component)==before,"foreign CID refuses transactionally");
        MemoryStream positive(bytes.data(),TSize(bytes.size()));
        require(PresetFile::loadPreset(&positive,cid,component,ctrl),"SDK preset load");
        require(save(component)==expected,"exact FV01 retained from actual preset");
        require(std::abs(ctrl->getParamNormalized(first)-gain)<1e-12,"controller adopts preset gain");
        // Prove an actual loaded module responds to a note/score, not merely
        // that the state container can be parsed. Only built pass writes audio.
        if(i==0) {
            auto a=capture_specimen(component,proc,false);
            require(!a.empty(),"loaded preset module render");
            Bytes edited;
            std::string status;
            if(first==2300) {
                PluginState<PolyTraits> state{};
                require(decode_plugin(expected,state)&&edit_command(state.author,"slice 0 0 2 pitch 500",status),"edit loaded poly score");
                edited=encode_plugin(state);
            } else {
                PluginState<SemanticTraits> state{};
                require(decode_plugin(expected,state)&&edit_command(state.author,"style 0 4",status),"edit loaded semantic score");
                edited=encode_plugin(state);
            }
            restore(component,edited);
            require(save(component)==edited,"edited actual module state retained");
            auto b=capture_specimen(component,proc,false);
            require(a.size()==b.size()&&a!=b,"authored edit changes actual module render");
        }
        restore(component,expected);
        const auto wave=capture_raw_module(component,proc,preset_schedule(first==2300),48000u*9);
        write_or_verify_wave(dir.parent_path()/"WorkshopRaw"/(name+".wav"),wave,create);
        require(save(component)==expected,"raw render retains exact preset state");
        std::cout<<"WORKSHOP_RAW_MODULE_PASS "<<name<<" original stereo float PCM"<<(create?" written":" exact extracted replay")<<"\n";
        if((first==2300&&i==0)||(first==2400&&i==2)) {
            for(bool refined:{false,true}) {
                const auto session=dir.parent_path().parent_path()/(refined?"WorkshopSessionRefined":"WorkshopSession");
                std::ifstream frameFile(session/"session-frames.txt");std::uint32_t frames=0;
                require(bool(frameFile>>frames)&&frames>0&&frames<=48000u*120,"session frame count");
                const std::string track=first==2300?"polyphoneme":"semantic-voices";
                const auto notes=load_schedule(session/(track+".csv"),frames);
                restore(component,expected);
                const auto stem=capture_raw_module(component,proc,notes,frames);
                write_or_verify_wave(session/"Stems"/(track+".wav"),stem,create);
                require(save(component)==expected,"composition retains exact preset state");
                std::cout<<(refined?"WORKSHOP_REFINED_STEM_PASS ":"WORKSHOP_SESSION_STEM_PASS ")<<track<<" "<<frames<<" frames\n";
            }
        }
        std::cout<<"WORKSHOP_VSTPRESET_PASS "<<name<<" exact component/controller adoption\n";
    }
    restore(component,original);
}
// Separate new bank; the eight historical workshop preset files and replay
// gates remain untouched. Exact actual module replay is required after extraction.
void expressive_preset_bank(IComponent* component,IAudioProcessor* proc,IEditController* ctrl,
                             const std::filesystem::path& dir,bool create,bool canonBank) {
    using namespace mhac::tts::foundry3;
    const FUID cid(0x83E0A7C1,0xF9B54D62,0xA149EC7D,0x40A3D8B6);
    auto original=save(component);
    if(create)std::filesystem::create_directories(dir);
    for(unsigned i=0;i<(canonBank?canonSpecimens.size():temperamentNames.size());++i) {
        PluginState<PolyTraits> state{};
        std::string status;
        require(edit_command(state.author,"preset "+std::to_string(canonBank?canonSpecimens[i].preset:i+8),status),"expressive preset command");
        if(canonBank) {
            require(edit_command(state.author,canonSpecimens[i].canon,status),"canon specimen grid");
            require(edit_command(state.author,canonSpecimens[i].shape,status),"canon specimen shape");
        }
        state.params[0]=.8;auto expected=encode_plugin(state);
        const std::string name=canonBank?canonSpecimens[i].name:temperamentNames[i];
        const auto path=dir/(name+".vstpreset");
        if(create) {
            restore(component,expected);
            require(save(component)==expected,"temperament module state");
            MemoryStream cs(expected.data(),TSize(expected.size()));
            ok(ctrl->setComponentState(&cs),"temperament controller state");
            MemoryStream stream;
            require(PresetFile::savePreset(&stream,cid,component),"temperament SDK save");
            require(stream.getSize()>48&&stream.getSize()<131072,"temperament preset bound");
            std::ofstream out(path,std::ios::binary);
            out.write(reinterpret_cast<const char*>(stream.getData()),static_cast<std::streamsize>(stream.getSize()));
            require(bool(out),"temperament preset write");
        }
        require(std::filesystem::file_size(path)>48&&std::filesystem::file_size(path)<131072,"temperament preset file bound");
        std::ifstream input(path,std::ios::binary);
        Bytes bytes{std::istreambuf_iterator<char>(input),std::istreambuf_iterator<char>()};
        restore(component,original);
        MemoryStream positive(bytes.data(),TSize(bytes.size()));
        require(PresetFile::loadPreset(&positive,cid,component,ctrl)&&save(component)==expected,"temperament exact SDK import");
        require(std::abs(ctrl->getParamNormalized(2300)-.8)<1e-12,"temperament controller gain");
        std::vector<ScheduledNote> notes;
        if(canonBank) {
            for(const auto& n:canon_specimen_notes(canonSpecimens[i]))
                notes.push_back({n.frame,n.on,n.channel,n.pitch,n.velocity,n.id});
        } else {
            for(unsigned lane=0;lane<8;++lane)notes.push_back({0,1,lane,60,96,lane+1});
            for(unsigned lane=0;lane<8;++lane)notes.push_back({48000*4,0,lane,60,0,lane+1});
        }
        const auto wave=capture_raw_module(component,proc,notes,canonBank?canonSpecimenFrames:48000u*5,
            canonBank?"CANON_RAW_PROFILE frames=":"TEMPERAMENT_RAW_PROFILE frames=");
        write_or_verify_wave(dir.parent_path()/(canonBank?"CanonRaw":"TemperamentRaw")/(name+".wav"),wave,create);
        require(save(component)==expected,"temperament stopped state exact");
        std::cout<<(canonBank?"CANON_VSTPRESET_PASS ":"TEMPERAMENT_VSTPRESET_PASS ")<<name<<" exact component and raw audio"<<(create?" written":" extracted replay")<<"\n";
    }
    restore(component,original);
    MemoryStream cs(original.data(),TSize(original.size()));
    ok(ctrl->setComponentState(&cs),"restore controller after temperament bank");
}
void exercise_module(const char* path,ParamID first,unsigned pass,const std::filesystem::path* specimenDir,
                     const std::filesystem::path* verifyPresetDir){
    auto host=owned(new HostApplication);std::string err;auto module=VST3::Hosting::Module::create(path,err);if(!module)throw std::runtime_error(err);const auto& factory=module->getFactory();factory.setHostContext(host.get());bool found=false;
    const std::string expectedProcessor=first==2300?"83E0A7C1F9B54D62A149EC7D40A3D8B6":"C69FD17698464E02B871A2C35169DF04";
    const std::string expectedController=first==2300?"2D6BE914715C48AD91FEA2B7C08356E2":"5A9C7E13A12D4F09B4C38D1E76F25AA9";
    const auto infos=factory.classInfos();require(infos.size()==2,"exact factory population");
    bool controllerFound=false;
    for(const auto& info:infos)if(info.category()==kVstComponentControllerClass) {
        require(info.ID().toString()==expectedController,"controller CID");controllerFound=true;
        auto ctrl=factory.createInstance<IEditController>(info.ID());require(bool(ctrl),"controller instantiate");
        ok(ctrl->initialize(host.get()),"controller initialize");require(ctrl->getParameterCount()==4,"parameter count");
        for(int32 i=0;i<4;++i){ParameterInfo p{};ok(ctrl->getParameterInfo(i,p),"param info");require(p.id==first+static_cast<ParamID>(i),"parameter identity");}
        ok(ctrl->terminate(),"controller terminate");
    }
    require(controllerFound,"missing controller factory");
    for(const auto& info:infos)if(info.category()==kVstAudioEffectClass){
        require(info.ID().toString()==expectedProcessor,"processor CID");
        std::cout<<"FACTORY_CIDS "<<expectedProcessor<<" "<<expectedController<<"\n";
        found=true;auto c=factory.createInstance<IComponent>(info.ID());require(bool(c),"component");FUnknownPtr<IAudioProcessor> proc(c.get());require(proc.getInterface()!=nullptr,"processor");ok(c->initialize(host.get()),"initialize");require(c->getBusCount(kAudio,kInput)==0,"unexpected audio input");require(c->getBusCount(kAudio,kOutput)==1,"output count");require(c->getBusCount(kEvent,kInput)==1,"event input");SpeakerArrangement out=SpeakerArr::kStereo;ok(proc->setBusArrangements(nullptr,0,&out,1),"arrangement");ok(c->activateBus(kAudio,kOutput,0,true),"activate audio");ok(c->activateBus(kEvent,kInput,0,true),"activate events");
        const std::array<std::pair<double,int32>,4> configs{{{44100.,1},{48000.,64},{88200.,128},{96000.,511}}};for(const auto& cfg:configs)exercise_session(c.get(),proc.getInterface(),first,cfg.first,cfg.second);
        ProcessSetup denseSetup{kRealtime,kSample64,128,48000.0};ok(proc->setupProcessing(denseSetup),"64-bit setup");ok(c->setActive(true),"64-bit active");ok(proc->setProcessing(true),"64-bit processing");transport_and_dense(proc.getInterface(),first,48000,128);ok(proc->setProcessing(false),"64-bit stop");ok(c->setActive(false),"64-bit deactivate");
        performance_continuity(c.get(),proc.getInterface(),first);
        const auto tail=proc->getTailSamples();const auto latency=proc->getLatencySamples();
        if(pass==1&&specimenDir)render_module_specimens(c.get(),proc.getInterface(),first,*specimenDir,info.name());
        if(pass==1&&(specimenDir||verifyPresetDir)) {
            for(const auto& ci:infos)if(ci.category()==kVstComponentControllerClass) {
                auto ctrl=factory.createInstance<IEditController>(ci.ID());
                require(bool(ctrl),"preset controller instantiate");ok(ctrl->initialize(host.get()),"preset controller init");
                const auto bank=specimenDir?*specimenDir/"Presets":*verifyPresetDir;
                workshop_preset_bank(c.get(),proc.getInterface(),ctrl.get(),first,bank,specimenDir!=nullptr);
                if(first==2300) {
                    expressive_preset_bank(c.get(),proc.getInterface(),ctrl.get(),bank.parent_path()/"TemperamentPresets",specimenDir!=nullptr,false);
                    expressive_preset_bank(c.get(),proc.getInterface(),ctrl.get(),bank.parent_path()/"CanonPresets",specimenDir!=nullptr,true);
                }
                ok(ctrl->terminate(),"preset controller terminate");
            }
        }
        ok(c->terminate(),"terminate");std::cout<<"VST_TTS_HOST_PASS name="<<info.name()<<" reload_pass="<<pass<<" configs="<<configs.size()<<" tail="<<tail<<" latency="<<latency<<"\n";break;
    }
    require(found,"no audio component");
}
}
int main(int argc,char** argv){
    try{
        require(argc==3||argc==4||argc==5,"usage: mhac_tts_sdk_probe bundle first-param-id [specimen-dir | --verify-presets preset-dir]");
        const ParamID first=ParamID(std::stoul(argv[2]));
        std::filesystem::path dir;const std::filesystem::path* specimenPtr=nullptr;const std::filesystem::path* verifyPtr=nullptr;
        if(argc==4){dir=argv[3];specimenPtr=&dir;}
        if(argc==5){require(std::string_view(argv[3])=="--verify-presets","preset verification option");dir=argv[4];verifyPtr=&dir;}
        for(unsigned pass=1;pass<=2;++pass)exercise_module(argv[1],first,pass,specimenPtr,verifyPtr);
        return 0;
    }
    catch(const std::exception& e){std::cerr<<"VST_TTS_HOST_FAIL "<<e.what()<<"\n";return 1;}
}
