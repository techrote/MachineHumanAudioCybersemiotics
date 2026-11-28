#include "vst_common.hpp"
#include "public.sdk/source/main/pluginfactory.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>

using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
using namespace mhac::tts;
using namespace mhac::tts::vst;
const FUID processorID(0xE3B14C6F,0x32DA44F1,0xA221D983,0x6F4AC587);
const FUID controllerID(0x8D4750C2,0xB91E4F36,0xA3F7C012,0x5EDE2B9A);
constexpr ParamID firstID=2100;
constexpr unsigned count=7;

bool read_logos_project(IBStream* s,LogosProjectState& project){
    std::array<std::uint8_t,4> magic{};if(!read_exact(s,magic.data(),4))return false;
    if(magic==std::array<std::uint8_t,4>{{'L','G','0','1'}}){
        StateBytes<7> b{};std::copy(magic.begin(),magic.end(),b.begin());if(!read_exact(s,b.data()+4,int32(b.size()-4)))return false;LogosPatch p{};if(!decode_logos(b,p))return false;project=logos_project_from_legacy(p);return true;
    }
    if(magic==std::array<std::uint8_t,4>{{'L','G','0','2'}}){
        LogosProjectBytes b{};std::copy(magic.begin(),magic.end(),b.begin());if(!read_exact(s,b.data()+4,int32(b.size()-4)))return false;return decode_logos_project(b,project);
    }
    return false;
}
tresult write_logos_project(IBStream* s,const LogosProjectState& project){const auto b=encode_logos_project(project);return write_exact(s,b.data(),int32(b.size()));}

class Processor final: public AudioEffect {
    Logos engine_{};
    LogosProjectState project_=logos_project_defaults();
    mhac::mainline::StateBridge<LogosProjectState> state_{project_};
    MonoNotePriority<32> notes_{};
    std::atomic<bool> lifecycleReset_{false};
    double sr_=48000.0;

    void apply_project(const LogosProjectState& p) noexcept {project_=p;engine_.set_parameters(logos_parameters(project_.patch));engine_.set_document(project_.phrase);}
    bool apply_parameter(unsigned i,ParamValue v) noexcept {
        if(i>=count||!std::isfinite(v)||v<0.0||v>1.0)return false;
        project_.patch[i]=float(v);
        if(i==5){project_.phrase=make_program_document(phrase_index(project_.patch[5]),project_.phrase.generation+1);engine_.set_document(project_.phrase);}else engine_.set_parameters(logos_parameters(project_.patch));
        return true;
    }
    void apply_pending() noexcept {
        if(lifecycleReset_.exchange(false,std::memory_order_acq_rel)){notes_.clear();engine_.reset();}
        LogosProjectState p{};if(state_.take(p))apply_project(p);
    }
    void publish() noexcept {project_.phrase=engine_.document();state_.publish(project_);}
    using Cursors=std::array<ParamCursor,count>;
    bool parameters(Cursors& c,int32 sample,bool flush=false) noexcept {
        for(unsigned i=0;i<count;++i){if(c[i].malformed)return false;while(c[i].pending&&(flush||c[i].offset<=sample)){if(!apply_parameter(i,c[i].value))return false;c[i].next();if(c[i].malformed)return false;}}return true;
    }
    bool events(EventCursor& e,int32 sample) noexcept {
        if(e.malformed)return false;while(e.pending&&e.event.sampleOffset<=sample){if(e.event.busIndex!=0)return false;if(e.event.type==Event::kNoteOnEvent){if(!notes_.note_on(e.event.noteOn,engine_))return false;}else if(e.event.type==Event::kNoteOffEvent){if(!notes_.note_off(e.event.noteOff,engine_))return false;}e.next();if(e.malformed)return false;}return true;
    }
    template<class T> tresult audio(ProcessData& d,Cursors& c,EventCursor& ev){
        auto& bus=d.outputs[0];auto* info=getAudioOutput(0);if(!info)return kResultFalse;const int32 channels=bus.numChannels;if(channels<0||channels>2)return kResultFalse;
        T** out=nullptr;if constexpr(std::is_same_v<T,Sample32>)out=bus.channelBuffers32;else out=bus.channelBuffers64;std::array<T*,2> ptr{};uint64 silence=channels?((uint64(1)<<channels)-1):0;
        for(int32 ch=0;ch<channels;++ch){if(info->isActive()&&(!out||!out[ch]))return kResultFalse;if(out)ptr[ch]=out[ch];if(!info->isActive()&&ptr[ch])std::fill_n(ptr[ch],d.numSamples,T(0));}
        engine_.begin_block();for(int32 i=0;i<d.numSamples;++i){if(!parameters(c,i)||!events(ev,i))return kResultFalse;const T y=T(engine_.tick());for(int32 ch=0;ch<channels;++ch)if(info->isActive()&&ptr[ch]){ptr[ch][i]=y;if(y!=T(0))silence&=~(uint64(1)<<ch);}}bus.silenceFlags=silence;return kResultOk;
    }
public:
    Processor(){setControllerClass(controllerID);apply_project(project_);}static FUnknown* create(void*){return static_cast<IAudioProcessor*>(new Processor);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {const auto r=AudioEffect::initialize(ctx);if(r!=kResultOk)return r;addAudioOutput(STR16("Output"),SpeakerArr::kStereo);addEventInput(STR16("Notes"),16);return kResultOk;}
    tresult PLUGIN_API setBusArrangements(SpeakerArrangement* in,int32 ni,SpeakerArrangement* out,int32 no) override {if(ni!=0||no!=1||!out||(out[0]!=SpeakerArr::kMono&&out[0]!=SpeakerArr::kStereo))return kResultFalse;return AudioEffect::setBusArrangements(in,ni,out,no);}
    tresult PLUGIN_API canProcessSampleSize(int32 size) override{return size==kSample32||size==kSample64?kResultTrue:kResultFalse;}
    tresult PLUGIN_API setupProcessing(ProcessSetup& setup) override {if(!valid_rate(setup.sampleRate))return kResultFalse;const auto r=AudioEffect::setupProcessing(setup);if(r==kResultOk){sr_=setup.sampleRate;notes_.clear();if(!engine_.prepare(sr_))return kResultFalse;apply_pending();apply_project(project_);publish();}return r;}
    tresult PLUGIN_API setActive(TBool active) override {const auto r=AudioEffect::setActive(active);if(r==kResultOk){apply_pending();notes_.clear();engine_.reset();apply_project(project_);publish();}return r;}
    tresult PLUGIN_API setProcessing(TBool active) override {if(!active){notes_.clear();engine_.reset();}return kResultOk;}
    uint32 PLUGIN_API getLatencySamples() override{return 0;}uint32 PLUGIN_API getTailSamples() override{return 0;}
    tresult PLUGIN_API setState(IBStream* s) override {LogosProjectState p{};if(!read_logos_project(s,p))return kResultFalse;state_.request(p);lifecycleReset_.store(true,std::memory_order_release);return kResultOk;}
    tresult PLUGIN_API getState(IBStream* s) override {return write_logos_project(s,state_.snapshot());}
    tresult PLUGIN_API process(ProcessData& d) override {
        if(d.numSamples<0||d.numInputs!=0||d.numOutputs<0||d.numOutputs>1||(d.numOutputs&&!d.outputs))return kResultFalse;const int32 eventCount=d.inputEvents?d.inputEvents->getEventCount():0;if(eventCount<0||eventCount>4096)return kResultFalse;
        apply_pending();struct Publish{Processor& p;~Publish(){p.publish();}} publishGuard{*this};Cursors c{};
        if(d.inputParameterChanges){const auto n=d.inputParameterChanges->getParameterCount();if(n<0||n>4096)return kResultFalse;for(int32 i=0;i<n;++i){auto* q=d.inputParameterChanges->getParameterData(i);if(!q)continue;const auto id=q->getParameterId();if(id>=firstID&&id<firstID+count){const auto idx=id-firstID;if(c[idx].q)return kResultFalse;const auto points=q->getPointCount();if(points<0||points>4096)return kResultFalse;c[idx].init(q,d.numSamples);if(c[idx].malformed)return kResultFalse;}}}
        if(d.numSamples==0){if(eventCount!=0)return kResultFalse;return parameters(c,0,true)?kResultOk:kResultFalse;}EventCursor ev(d.inputEvents,d.numSamples);if(ev.malformed)return kResultFalse;
        if(d.numOutputs==0){engine_.begin_block();for(int32 i=0;i<d.numSamples;++i){if(!parameters(c,i)||!events(ev,i))return kResultFalse;(void)engine_.tick();}return kResultOk;}if(d.symbolicSampleSize==kSample32)return audio<Sample32>(d,c,ev);if(d.symbolicSampleSize==kSample64)return audio<Sample64>(d,c,ev);return kResultFalse;
    }
};

class Controller final: public EditController {
public:
    static FUnknown* create(void*){return static_cast<IEditController*>(new Controller);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {const auto r=EditController::initialize(ctx);if(r!=kResultOk)return r;
        parameters.addParameter(STR16("Pitch (-24..24 st)"),nullptr,0,logosDefaults[0],ParameterInfo::kCanAutomate,firstID+0);parameters.addParameter(STR16("Speech rate"),nullptr,0,logosDefaults[1],ParameterInfo::kCanAutomate,firstID+1);parameters.addParameter(STR16("Whisper"),nullptr,0,logosDefaults[2],ParameterInfo::kCanAutomate,firstID+2);parameters.addParameter(STR16("Formant shift"),nullptr,0,logosDefaults[3],ParameterInfo::kCanAutomate,firstID+3);parameters.addParameter(STR16("Articulation"),nullptr,0,logosDefaults[4],ParameterInfo::kCanAutomate,firstID+4);
        auto* phrase=new StringListParameter(STR16("Phrase program"),firstID+5);phrase->appendString(STR16("Machine voice"));phrase->appendString(STR16("Hello world"));phrase->appendString(STR16("Word grows mouth"));phrase->appendString(STR16("Signal becomes song"));phrase->appendString(STR16("Artificial articulation"));phrase->appendString(STR16("Uncertain source"));phrase->appendString(STR16("Sound poetry"));phrase->appendString(STR16("Speak in circuits"));parameters.addParameter(phrase);parameters.addParameter(STR16("Gain"),nullptr,0,logosDefaults[6],ParameterInfo::kCanAutomate,firstID+6);return kResultOk;}
    tresult PLUGIN_API setComponentState(IBStream* s) override {LogosProjectState p{};if(!read_logos_project(s,p))return kResultFalse;for(unsigned i=0;i<count;++i)setParamNormalized(firstID+i,p.patch[i]);return kResultOk;}
};
}
BEGIN_FACTORY_DEF("MHAC","https://github.com/techrote/MachineHumanAudioCybersemiotics","")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC LOGOS",Vst::kDistributable,"Instrument|Synth","0.2.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC LOGOS Controller",0,"","0.2.0",kVstVersionString,Controller::create)
END_FACTORY
