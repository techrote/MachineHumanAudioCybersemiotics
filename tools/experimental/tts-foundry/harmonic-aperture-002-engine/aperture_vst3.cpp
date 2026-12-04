#include "host_bridge.hpp"
#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/vsteditcontroller.h"
#include "public.sdk/source/main/pluginfactory.h"
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
namespace ap=mhac::tts::aperture_engine;
const FUID processorID(0x26426B76,0x7F24408B,0xA54FA3D6,0x14D96F1B);
const FUID controllerID(0x91C52B18,0x83AD4C20,0xB94CD293,0xB4DC213A);
constexpr ParamID colourID=2500, openingID=2501;
bool read_state(IBStream* stream,ap::SpectralState& bytes) {
    int32 got=0; if(!stream||stream->read(bytes.data(),int32(bytes.size()),&got)!=kResultOk||got!=int32(bytes.size()))return false;
    std::uint8_t trailing=0;got=0;(void)stream->read(&trailing,1,&got);return got==0;
}
class Processor final:public AudioEffect {
    ap::HostBridge bridge_{};
    std::array<ap::Point,ap::hostLimit> colour_{},opening_{};
    std::array<ap::Event,ap::hostLimit> notes_{};
    std::array<Sample32,8192> discardL_{},discardR_{};
    bool configured_=false,active_=false;
public:
    Processor(){setControllerClass(controllerID);}
    static FUnknown* create(void*){return static_cast<IAudioProcessor*>(new Processor);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        auto r=AudioEffect::initialize(ctx);if(r!=kResultOk)return r;
        addAudioOutput(STR16("Output"),SpeakerArr::kStereo);addEventInput(STR16("Notes"),16);return kResultOk;
    }
    tresult PLUGIN_API setBusArrangements(SpeakerArrangement* in,int32 ni,SpeakerArrangement* out,int32 no) override {
        if(ni!=0||no!=1||!out||out[0]!=SpeakerArr::kStereo)return kResultFalse;
        return AudioEffect::setBusArrangements(in,ni,out,no);
    }
    tresult PLUGIN_API canProcessSampleSize(int32 size) override{return size==kSample32||size==kSample64?kResultTrue:kResultFalse;}
    tresult PLUGIN_API setupProcessing(ProcessSetup& s) override {
        if(active_||!mhac::tts::foundry3::rate_ok(s.sampleRate)||s.maxSamplesPerBlock<1||s.maxSamplesPerBlock>8192||canProcessSampleSize(s.symbolicSampleSize)!=kResultTrue)return kResultFalse;
        auto r=AudioEffect::setupProcessing(s);if(r==kResultOk)configured_=true;return r;
    }
    tresult PLUGIN_API setActive(TBool active) override {
        if(bool(active)==active_)return kResultOk;
        if(active&&(!configured_||!bridge_.prepare(processSetup.sampleRate,unsigned(processSetup.maxSamplesPerBlock))))return kResultFalse;
        auto r=AudioEffect::setActive(active);
        if(r==kResultOk){active_=bool(active);if(!active_)bridge_.deactivate();}
        else if(active)bridge_.deactivate();
        return r;
    }
    tresult PLUGIN_API setProcessing(TBool active) override {if(!active)bridge_.stop_processing();return kResultOk;}
    uint32 PLUGIN_API getLatencySamples() override{return 0;}
    uint32 PLUGIN_API getTailSamples() override{return static_cast<uint32>(std::ceil((configured_?processSetup.sampleRate:48000.)*.024));}
    tresult PLUGIN_API getState(IBStream* s) override {
        ap::SpectralState b;int32 written=0;
        return s&&bridge_.save_state(b)&&s->write(b.data(),int32(b.size()),&written)==kResultOk&&written==int32(b.size())?kResultOk:kResultFalse;
    }
    tresult PLUGIN_API setState(IBStream* s) override {
        ap::SpectralState b;return read_state(s,b)&&bridge_.request_state(b.data(),b.size())?kResultOk:kResultFalse;
    }
    tresult PLUGIN_API process(ProcessData& d) override {
        if(!active_||d.numSamples<0||d.numSamples>processSetup.maxSamplesPerBlock||d.numInputs!=0||d.numOutputs<0||d.numOutputs>1||
           (d.numOutputs&&!d.outputs)||(d.numSamples&&d.numOutputs!=1)||canProcessSampleSize(d.symbolicSampleSize)!=kResultTrue)return kResultFalse;
        if(d.numOutputs&&d.outputs[0].numChannels!=2&&
           !(d.numSamples==0&&d.outputs[0].numChannels==0))return kResultFalse;
        ap::Queue c{},o{};bool seenC=false,seenO=false;
        if(auto* changes=d.inputParameterChanges){
            int32 n=changes->getParameterCount();if(n<0||n>int32(ap::hostLimit))return kResultFalse;
            for(int32 i=0;i<n;++i){
                auto* q=changes->getParameterData(i);if(!q)return kResultFalse;
                auto id=q->getParameterId();if(id!=colourID&&id!=openingID)continue;
                auto& seen=id==colourID?seenC:seenO;auto& store=id==colourID?colour_:opening_;auto& dst=id==colourID?c:o;
                auto count=q->getPointCount();if(seen||count<0||count>int32(ap::hostLimit))return kResultFalse;seen=true;
                for(int32 j=0;j<count;++j){int32 at=0;double value=0;if(q->getPoint(j,at,value)!=kResultTrue||at<0)return kResultFalse;store[unsigned(j)]={unsigned(at),value};}
                dst={store.data(),unsigned(count)};
            }
        }
        unsigned count=0;
        if(auto* events=d.inputEvents){
            auto n=events->getEventCount();if(n<0||n>int32(ap::hostLimit))return kResultFalse;
            int32 last=-1;
            for(int32 i=0;i<n;++i){
                Steinberg::Vst::Event e{};if(events->getEvent(i,e)!=kResultOk||e.busIndex!=0||e.sampleOffset<0||e.sampleOffset>=d.numSamples||e.sampleOffset<last)return kResultFalse;last=e.sampleOffset;
                auto at=unsigned(e.sampleOffset);bool ok=true;
                if(e.type==Steinberg::Vst::Event::kNoteOnEvent){const auto& a=e.noteOn;ok=ap::translate_note(notes_[count++],at,ap::EventKind::On,a.noteId,a.channel,a.pitch,a.velocity,a.tuning);}
                else if(e.type==Steinberg::Vst::Event::kNoteOffEvent){const auto& a=e.noteOff;ok=ap::translate_note(notes_[count++],at,ap::EventKind::Off,a.noteId,a.channel,a.pitch,a.velocity,a.tuning);}
                else if(e.type==Steinberg::Vst::Event::kPolyPressureEvent){const auto& a=e.polyPressure;ok=ap::translate_note(notes_[count++],at,ap::EventKind::Pressure,a.noteId,a.channel,a.pitch,a.pressure);}
                if(!ok)return kResultFalse;
            }
        }
        ap::EventQueue q{notes_.data(),count};std::uint64_t flags=0;bool ok=false;
        if(!d.numSamples)ok=bridge_.process<Sample32>(nullptr,nullptr,0,c,o,q,nullptr,&flags,ap::AutomationMode::Linear);
        else {
            auto& bus=d.outputs[0];auto* info=getAudioOutput(0);if(!info)return kResultFalse;
            if(!info->isActive()){
                if(d.symbolicSampleSize==kSample32?!bus.channelBuffers32:!bus.channelBuffers64)return kResultFalse;
                ok=bridge_.process(discardL_.data(),discardR_.data(),unsigned(d.numSamples),c,o,q,nullptr,nullptr,ap::AutomationMode::Linear);
                flags=0; // no host samples written; no silence assertion
            }
            else
            if(d.symbolicSampleSize==kSample32){auto** b=bus.channelBuffers32;if(!b)return kResultFalse;ok=bridge_.process(b[0],b[1],unsigned(d.numSamples),c,o,q,nullptr,&flags,ap::AutomationMode::Linear);}
            else {auto** b=bus.channelBuffers64;if(!b)return kResultFalse;ok=bridge_.process(b[0],b[1],unsigned(d.numSamples),c,o,q,nullptr,&flags,ap::AutomationMode::Linear);}
        }
        if(ok&&d.numOutputs)d.outputs[0].silenceFlags=d.outputs[0].numChannels==0?0:flags;
        return ok?kResultOk:kResultFalse;
    }
};
class Controller final:public EditController {
public:
    static FUnknown* create(void*){return static_cast<IEditController*>(new Controller);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        auto r=EditController::initialize(ctx);if(r!=kResultOk)return r;
        parameters.addParameter(STR16("Excitation Colour"),nullptr,0,0,ParameterInfo::kCanAutomate,colourID);
        parameters.addParameter(STR16("Spectral Aperture"),nullptr,0,.5,ParameterInfo::kCanAutomate,openingID);return kResultOk;
    }
    tresult PLUGIN_API setComponentState(IBStream* s) override {
        ap::SpectralState b;ap::SpectralTargets t;
        if(!read_state(s,b)||!ap::decode_spectral(b.data(),b.size(),t))return kResultFalse;
        setParamNormalized(colourID,t.colour);setParamNormalized(openingID,t.opening);return kResultOk;
    }
};
}
BEGIN_FACTORY_DEF("MHAC","https://github.com/techrote/MachineHumanAudioCybersemiotics","")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC Harmonic Aperture",Vst::kDistributable,"Instrument|Synth","0.1.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC Harmonic Aperture Controller",0,"","0.1.0",kVstVersionString,Controller::create)
END_FACTORY
