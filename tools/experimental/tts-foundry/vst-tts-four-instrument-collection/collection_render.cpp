// Collection-only SDK host. Actual modules are admitted by the pinned archive gate.
// Schedule and raw capture routines derived from #837 M3 sdk_probe.cpp, exact blob:
// c974b67a217a3d93638bc900b1addf2b03a22895
#include "state.hpp"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/vstpresetfile.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace Steinberg;
using namespace Steinberg::Vst;
using namespace mhac::tts;
float collection_historical_score_velocity(unsigned velocity) noexcept;
namespace {
using Bytes=std::vector<std::uint8_t>;
void require(bool b,const char* where){if(!b)throw std::runtime_error(where);}
void ok(tresult r,const char* where){if(r!=kResultOk)throw std::runtime_error(std::string(where)+" result="+std::to_string(r));}
Bytes save(IComponent* c){
    MemoryStream s;ok(c->getState(&s),"getState");
    require(s.getSize()>0&&s.getSize()<131072,"state bounds");
    auto* p=reinterpret_cast<const std::uint8_t*>(s.getData());return {p,p+s.getSize()};
}
void restore(IComponent* c,const Bytes& b){
    MemoryStream s(const_cast<std::uint8_t*>(b.data()),TSize(b.size()));ok(c->setState(&s),"setState");
}
Bytes read(const std::filesystem::path& p){
    require(std::filesystem::file_size(p)<131072,"preset bounds");
    std::ifstream in(p,std::ios::binary);require(bool(in),"preset open");
    return {std::istreambuf_iterator<char>(in),std::istreambuf_iterator<char>()};
}
void write(const std::filesystem::path& p,const Bytes& b){
    std::ofstream out(p,std::ios::binary);out.write(reinterpret_cast<const char*>(b.data()),static_cast<std::streamsize>(b.size()));
    require(bool(out),"write bytes");
}
Bytes authored(const std::string& track){
    if(track=="logos"){
        LogosProjectState x{};x.phrase=make_phrase_document("fold the light",3101,PhrasePlaybackMode::OneShot);
        auto seq=apply_phone_sequence("F O L D TH AH L A I T",x.phrase);
        require(seq.accepted&&!seq.truncated&&x.phrase.valid(),"LOGOS authored phones");
        x.patch[1]=.20f;x.patch[2]=.04f;x.patch[3]=.61f;x.patch[4]=.78f;x.patch[6]=.84f;
        for(std::size_t i=0;i<x.phrase.count;++i){
            x.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%5u)-2)*140);
            if(i==1||i==7){x.phrase.performance[i].stress=35;x.phrase.performance[i].durationMs=170;}
        }
        require(x.phrase.valid(),"LOGOS final authored phrase");
        const auto b=encode_logos_project(x);return {b.begin(),b.end()};
    }
    require(track=="articulum","no first-wave authoring for this track");
    ArticulumProjectState x{};x.phrase=make_phrase_document("a door of glass",3102,PhrasePlaybackMode::Loop);
    require(x.phrase.valid()&&!x.phrase.truncated,"ARTICULUM authored phrase");
    x.patch[3]=.10f;x.patch[4]=.09f;x.patch[5]=.48f;x.patch[6]=.88f;
    for(std::size_t i=0;i<x.phrase.count;++i)
        x.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%7u)-3)*105);
    x.automatic=true;x.plan=plan_articulation(x.phrase);require(x.plan.valid(),"authored AR03 plan");
    const auto b=encode_articulum_project(x);return {b.begin(),b.end()};
}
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
void raw_u16(std::vector<std::uint8_t>& b,std::uint16_t x){b.push_back(static_cast<std::uint8_t>(x));b.push_back(static_cast<std::uint8_t>(x>>8));}
void raw_u32(std::vector<std::uint8_t>& b,std::uint32_t x){raw_u16(b,static_cast<std::uint16_t>(x));raw_u16(b,static_cast<std::uint16_t>(x>>16));}
void raw_tag(std::vector<std::uint8_t>& b,const char* s){for(unsigned i=0;i<4;++i)b.push_back(static_cast<std::uint8_t>(s[i]));}
std::vector<std::uint8_t> capture_raw_module(IComponent* c,IAudioProcessor* proc,
        const std::vector<ScheduledNote>& notes,std::uint32_t frames,bool historicalReciprocal) {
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
    for(std::uint32_t frame=0;frame<frames;) {
        const auto n=std::min<std::uint32_t>(block,frames-frame);
        data.numSamples=static_cast<int32>(n);events.clear();l.fill(0);r.fill(0);bus.silenceFlags=0;
        while(next<notes.size()&&notes[next].frame<frame+n) {
            const auto& x=notes[next++];require(x.frame>=frame,"late scheduled event");
            Event e{};e.sampleOffset=static_cast<int32>(x.frame-frame);e.busIndex=0;
            if(x.on) {
                e.type=Event::kNoteOnEvent;e.noteOn.channel=static_cast<int16>(x.channel);
                e.noteOn.pitch=static_cast<int16>(x.pitch);e.noteOn.velocity=historicalReciprocal ? collection_historical_score_velocity(x.velocity) : static_cast<float>(x.velocity)/127.f;
                e.noteOn.noteId=static_cast<int32>(x.id);e.noteOn.tuning=0;
            } else {
                e.type=Event::kNoteOffEvent;e.noteOff.channel=static_cast<int16>(x.channel);
                e.noteOff.pitch=static_cast<int16>(x.pitch);e.noteOff.velocity=0;
                e.noteOff.noteId=static_cast<int32>(x.id);e.noteOff.tuning=0;
            }
            ok(events.addEvent(e),"raw scheduled MIDI event");
        }
        ok(proc->process(data),"raw actual module render");
        for(unsigned j=0;j<n;++j)for(float sample:{l[j],r[j]}) {
            require(std::isfinite(sample)&&std::abs(sample)<=1.f,"raw module sample bounds (nonfinite or above full scale; no limiter)");
            peak=std::max(peak,std::abs(static_cast<double>(sample)));energy+=double(sample)*sample;
            std::uint32_t bits=0;std::memcpy(&bits,&sample,sizeof(bits));raw_u32(wav,bits);
        }
        frame+=n;
    }
    while(next<notes.size()&&notes[next].frame==frames&&!notes[next].on)++next;
    require(next==notes.size()&&energy>1e-8&&wav.size()==44u+frames*8u,"complete nontrivial raw module capture");
    std::cout<<"PROCESS_FORMAT sample_rate=48000 block=128 latency="<<proc->getLatencySamples()<<" tail="<<proc->getTailSamples()<<"\n";
    ok(proc->setProcessing(false),"raw module stop");ok(c->setActive(false),"raw module deactivate");
    std::cout<<"RAW_STEREO frames="<<frames<<" peak="<<peak<<" rms="<<std::sqrt(energy/(2.*frames))<<"\n";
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

}
int main(int argc,char** argv){
    try{
        require(argc==8,"usage: renderer bundle track schedule.csv preset.vstpreset output.wav state.bin create|load|load-exact|load-exact-fresh|inspect");
        const std::string track=argv[2],action=argv[7];
        require(track=="logos"||track=="articulum"||track=="polyphoneme"||track=="semantic-voices","track");
        const bool lg=track=="logos",ar=track=="articulum",pp=track=="polyphoneme";
        const ParamID first=lg?2100:ar?2200:pp?2300:2400;
        const int32 count=(lg||ar)?7:4;
        const FUID cid=lg?FUID(0xE3B14C6F,0x32DA44F1,0xA221D983,0x6F4AC587):
                       ar?FUID(0x5F86D4A1,0xC7284A91,0xB8C12F7D,0xE09A6354):
                       pp?FUID(0x83E0A7C1,0xF9B54D62,0xA149EC7D,0x40A3D8B6):
                          FUID(0xC69FD176,0x98464E02,0xB871A2C3,0x5169DF04);
        const std::string processor=lg?"E3B14C6F32DA44F1A221D9836F4AC587":
                                    ar?"5F86D4A1C7284A91B8C12F7DE09A6354":
                                    pp?"83E0A7C1F9B54D62A149EC7D40A3D8B6":"C69FD17698464E02B871A2C35169DF04";
        const std::string controller=lg?"8D4750C2B91E4F36A3F7C0125EDE2B9A":
                                     ar?"D21A8E9063CF4B109A287E5B4471C2DF":
                                     pp?"2D6BE914715C48AD91FEA2B7C08356E2":"5A9C7E13A12D4F09B4C38D1E76F25AA9";
        auto host=owned(new HostApplication);std::string error;
        auto module=VST3::Hosting::Module::create(argv[1],error);if(!module)throw std::runtime_error(error);
        const auto& factory=module->getFactory();factory.setHostContext(host.get());
        const auto infos=factory.classInfos();require(infos.size()==2,"exact two-class factory");
        IPtr<IComponent> component;IPtr<IEditController> ctrl;
        for(const auto& info:infos){
            if(info.category()==kVstAudioEffectClass){
                require(!component&&info.ID().toString()==processor,"processor CID");
                component=factory.createInstance<IComponent>(info.ID());
            }else if(info.category()==kVstComponentControllerClass){
                require(!ctrl&&info.ID().toString()==controller,"controller CID");
                ctrl=factory.createInstance<IEditController>(info.ID());
            }else require(false,"unexpected factory class");
        }
        require(component&&ctrl,"both factory classes");
        FUnknownPtr<IAudioProcessor> proc(component.get());require(proc.getInterface()!=nullptr,"audio processor");
        ok(component->initialize(host.get()),"initialize processor");ok(ctrl->initialize(host.get()),"initialize controller");
        require(ctrl->getParameterCount()==count,"parameter count");
        for(int32 i=0;i<count;++i){ParameterInfo p{};ok(ctrl->getParameterInfo(i,p),"parameter info");require(p.id==first+static_cast<ParamID>(i),"parameter ID");}
        require(component->getBusCount(kAudio,kInput)==0&&component->getBusCount(kAudio,kOutput)==1&&component->getBusCount(kEvent,kInput)==1,"bus topology");
        SpeakerArrangement stereo=SpeakerArr::kStereo;ok(proc->setBusArrangements(nullptr,0,&stereo,1),"stereo arrangement");
        ok(component->activateBus(kAudio,kOutput,0,true),"activate output");ok(component->activateBus(kEvent,kInput,0,true),"activate notes");
        std::cout<<"FACTORY_CIDS "<<processor<<" "<<controller<<"\n";
        require(action=="create"||action=="load"||action=="load-exact"||action=="load-exact-fresh"||action=="inspect","action");
        if(action=="create"){
            const auto expected=authored(track);restore(component.get(),expected);
            require(save(component.get())==expected,"actual authored component exact state");
            MemoryStream state(const_cast<std::uint8_t*>(expected.data()),TSize(expected.size()));
            ok(ctrl->setComponentState(&state),"controller authored adoption");
            MemoryStream stream;require(PresetFile::savePreset(&stream,cid,component.get()),"actual SDK preset save");
            require(stream.getSize()>48&&stream.getSize()<131072,"saved preset size");
            const auto* p=reinterpret_cast<const std::uint8_t*>(stream.getData());
            write(argv[4],Bytes(p,p+stream.getSize()));
        }
        auto bytes=read(argv[4]);require(bytes.size()>48,"preset payload");
        const auto before=save(component.get());
        const FUID wrong=lg?FUID(0x5F86D4A1,0xC7284A91,0xB8C12F7D,0xE09A6354):FUID(0xE3B14C6F,0x32DA44F1,0xA221D983,0x6F4AC587);
        MemoryStream foreign(bytes.data(),TSize(bytes.size()));
        require(!PresetFile::loadPreset(&foreign,wrong,component.get(),ctrl.get())&&save(component.get())==before,"foreign CID transactional refusal");
        auto malformed=before;malformed[0]^=0x7f;MemoryStream invalid(malformed.data(),TSize(malformed.size()));
        require(component->setState(&invalid)!=kResultOk&&save(component.get())==before,"malformed state transactional refusal");
        MemoryStream positive(bytes.data(),TSize(bytes.size()));
        require(PresetFile::loadPreset(&positive,cid,component.get(),ctrl.get()),"actual SDK preset restore");
        const auto expected=save(component.get());
        // Historical M3 modes retain their original generated-state gate. The
        // convergence driver independently compares the exact Comp chunk of
        // each authentic pinned preset to this actual SDK state witness.
        if((lg||ar)&&(action=="create"||action=="load"))require(expected==authored(track),"authored first-wave exact preset state");
        if(action=="inspect"){
            write(argv[6],expected);
            ok(ctrl->terminate(),"controller terminate");ok(component->terminate(),"component terminate");
            std::cout<<"COLLECTION_PRESET_PASS "<<track<<"\n";return 0;
        }
        constexpr std::uint32_t frames=48000u*32u;
        const auto notes=load_schedule(argv[3],frames);
        // Fresh cumulative scores share Foundry's explicit binary32 normalization.
        // Legacy renderer modes retain their original behavior. On Linux keep
        // the first-wave legacy arithmetic; only the new second-wave producer
        // has adopted explicit reciprocal multiplication there.
        bool historicalReciprocal=action=="load-exact-fresh" && !(lg||ar);
#ifdef _WIN32
        historicalReciprocal=action=="load-exact-fresh";
#endif
        const auto wave=capture_raw_module(component.get(),proc.getInterface(),notes,frames,historicalReciprocal);
        require(save(component.get())==expected,"exact stopped-save state after render");
        write_or_verify_wave(argv[5],wave,true);write(argv[6],expected);
        ok(ctrl->terminate(),"controller terminate");ok(component->terminate(),"component terminate");
        std::cout<<"COLLECTION_TRACK_PASS "<<track<<" events="<<notes.size()<<" frames="<<frames<<"\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"COLLECTION_TRACK_FAIL "<<e.what()<<"\n";return 1;}
}
