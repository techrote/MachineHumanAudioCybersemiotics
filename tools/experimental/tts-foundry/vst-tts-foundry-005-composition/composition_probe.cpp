// Reuse the qualified M5 SDK probe's frame-exact schedule and float WAV renderer.
#define main mhac_existing_sdk_probe_main
#include "../vst-tts-foundry-003/sdk_probe.cpp"
#undef main
#include "../vst-tts-foundry-001/state.hpp"

namespace {
template<typename Array> Array state_array(IComponent* c) {
    const auto raw=save(c);Array a{};
    require(raw.size()==a.size(),"first-wave preset state size");
    std::copy(raw.begin(),raw.end(),a.begin());return a;
}
template<typename Array> void adopt(IComponent* c,IEditController* ctrl,const Array& a) {
    const std::vector<std::uint8_t> bytes(a.begin(),a.end());
    restore(c,bytes);require(save(c)==bytes,"exact authored state adoption");
    MemoryStream stream(const_cast<std::uint8_t*>(a.data()),TSize(a.size()));
    ok(ctrl->setComponentState(&stream),"controller authored state");
}
void render_first_wave(const char* bundle,const char* mode,const std::filesystem::path& preset,
                       const std::filesystem::path& schedule,const std::filesystem::path& output,
                       const std::filesystem::path& edited,unsigned pass) {
    using namespace mhac::tts;
    const bool logos=std::string_view(mode)=="logos";
    require(logos||std::string_view(mode)=="articulum","instrument");
    const FUID cid=logos?FUID(0xE3B14C6F,0x32DA44F1,0xA221D983,0x6F4AC587):
                         FUID(0x5F86D4A1,0xC7284A91,0xB8C12F7D,0xE09A6354);
    const std::string expected=logos?"E3B14C6F32DA44F1A221D9836F4AC587":"5F86D4A1C7284A91B8C12F7D0E09A6354";
    const std::string expectedCtrl=logos?"8D4750C2B91E4F36A3F7C0125EDE2B9A":"D21A8E9063CF4B109A287E5B4471C2DF";
    auto host=owned(new HostApplication);std::string error;
    auto module=VST3::Hosting::Module::create(bundle,error);
    if(!module)throw std::runtime_error(error);
    const auto& factory=module->getFactory();factory.setHostContext(host.get());
    IPtr<IComponent> c;IPtr<IEditController> ctrl;
    for(const auto& info:factory.classInfos()) {
        if(info.category()==kVstAudioEffectClass) {
            require(info.ID().toString()==expected,"processor CID");c=factory.createInstance<IComponent>(info.ID());
        } else if(info.category()==kVstComponentControllerClass) {
            require(info.ID().toString()==expectedCtrl,"controller CID");ctrl=factory.createInstance<IEditController>(info.ID());
        }
    }
    require(c&&ctrl,"qualified factory");FUnknownPtr<IAudioProcessor> proc(c.get());require(proc.getInterface(),"processor");
    ok(c->initialize(host.get()),"component init");ok(ctrl->initialize(host.get()),"controller init");
    require(c->getBusCount(kAudio,kInput)==0&&c->getBusCount(kAudio,kOutput)==1&&c->getBusCount(kEvent,kInput)==1,"bus topology");
    SpeakerArrangement stereo=SpeakerArr::kStereo;
    ok(proc->setBusArrangements(nullptr,0,&stereo,1),"stereo");
    ok(c->activateBus(kAudio,kOutput,0,true),"activate audio");ok(c->activateBus(kEvent,kInput,0,true),"activate event");
    auto in=owned(FileStream::open((pass==1?preset:edited).string().c_str(),"rb"));require(bool(in),"open standard preset");
    require(PresetFile::loadPreset(in,cid,c.get(),ctrl.get()),"actual module preset load");in.reset();
    if(pass==1) {
        if(logos) {
            LogosProjectState s{};require(decode_logos_project(state_array<LogosProjectBytes>(c.get()),s),"decode LOGOS source preset");
            s.phrase=make_phrase_document("fold the light",4001,PhrasePlaybackMode::OneShot);
            const auto parsed=apply_phone_sequence("F O L D TH AH L A I T",s.phrase);
            require(parsed.accepted&&!parsed.truncated&&s.phrase.valid(),"authored phoneme sequence");
            for(std::size_t i=0;i<s.phrase.count;++i)s.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%5u)-2)*140);
            adopt(c.get(),ctrl.get(),encode_logos_project(s));
        } else {
            ArticulumProjectState s{};require(decode_articulum_project(state_array<ArticulumProjectBytes>(c.get()),s),"decode ARTICULUM source preset");
            s.phrase=make_phrase_document("a door of glass",5001,PhrasePlaybackMode::Loop);
            require(s.phrase.valid()&&!s.phrase.truncated,"authored ARTICULUM phrase");
            for(std::size_t i=0;i<s.phrase.count;++i)s.phrase.performance[i].pitchCents=static_cast<std::int16_t>((int(i%7u)-3)*105);
            s.plan=plan_articulation(s.phrase);require(s.plan.valid(),"authored tract plan");s.automatic=true;
            adopt(c.get(),ctrl.get(),encode_articulum_project(s));
        }
        auto out=owned(FileStream::open(edited.string().c_str(),"wb"));require(bool(out),"open edited standard preset");
        require(PresetFile::savePreset(out,cid,c.get()),"save authored standard preset");
    }
    const auto authored=save(c.get());
    const auto wave=capture_raw_module(c.get(),proc.getInterface(),load_schedule(schedule,1536000),1536000);
    write_or_verify_wave(output,wave,pass==1);
    require(save(c.get())==authored,"authored state retained through performance");
    ok(ctrl->terminate(),"controller terminate");ok(c->terminate(),"component terminate");
    std::cout<<"FOUR_INSTRUMENT_FIRST_WAVE_PASS "<<mode<<" reload="<<pass<<" frames=1536000\n";
}
}
int main(int argc,char** argv) {
    try {
        require(argc==7,"usage: composition_probe bundle logos|articulum source.vstpreset schedule.csv stem.wav edited.vstpreset");
        for(unsigned pass=1;pass<=2;++pass)render_first_wave(argv[1],argv[2],argv[3],argv[4],argv[5],argv[6],pass);
        return 0;
    } catch(const std::exception& e) {
        std::cerr<<"FOUR_INSTRUMENT_FAIL "<<e.what()<<"\n";return 1;
    }
}
