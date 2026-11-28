#include "vst_common.hpp"
#include "public.sdk/source/main/pluginfactory.h"
#include "vstgui/plugin-bindings/vst3editor.h"
#include "vstgui/lib/controls/ctextedit.h"
#include "vstgui/lib/controls/ctextlabel.h"
#include "vstgui/lib/controls/cbuttons.h"
#include "vstgui/uidescription/icontroller.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>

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
    PhraseMailbox phraseMailbox_{};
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
        const bool reset=lifecycleReset_.exchange(false,std::memory_order_acq_rel);
        if(reset){notes_.clear();engine_.reset();PhraseCommand ignored{};if(phraseMailbox_.consume(ignored))phraseMailbox_.mark_applied(ignored.generation);}
        LogosProjectState p{};if(state_.take(p))apply_project(p);
        if(!reset){
            PhraseCommand command{};
            if(phraseMailbox_.consume(command)){
                if(command.kind==PhraseCommandKind::Cancel){notes_.clear();engine_.cancel_phrase();engine_.note_off();}
                else {
                    project_.phrase=command.document;
                    if(command.kind==PhraseCommandKind::Apply&&notes_.active_count()==0)engine_.note_off();
                    engine_.set_document(project_.phrase);
                    if(command.kind==PhraseCommandKind::Audition){notes_.clear();engine_.note_on(60.0,.82,true);}
                }
                phraseMailbox_.mark_applied(command.generation);
            }
        }
    }
    void send_phrase_status(const PhraseSubmitResult& result) {
        if(auto message=owned(allocateMessage())){
            message->setMessageID("MHAC.LogosPhrase.Status");
            auto* a=message->getAttributes();a->setInt("Status",static_cast<int64>(result.status));a->setInt("Generation",result.generation);a->setInt("Superseded",result.supersededGeneration);
            (void)sendMessage(message);
        }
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
    tresult PLUGIN_API notify(IMessage* message) override {
        if(!message)return kInvalidArgument;
        if(std::strcmp(message->getMessageID(),"MHAC.LogosPhrase.Command")!=0)return AudioEffect::notify(message);
        int64 kindValue=-1,generationValue=0;auto* a=message->getAttributes();
        if(a->getInt("Kind",kindValue)!=kResultOk||a->getInt("Generation",generationValue)!=kResultOk||generationValue<=0||generationValue>0xffffffffll){PhraseSubmitResult rejected{};send_phrase_status(rejected);return kResultOk;}
        PhraseCommand command{};command.kind=static_cast<PhraseCommandKind>(kindValue);command.generation=static_cast<std::uint32_t>(generationValue);
        if(command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Audition){
            const void* data=nullptr;uint32 bytes=0;
            if(a->getBinary("Phrase",data,bytes)!=kResultOk||!data||bytes!=kPhraseWireBytes){PhraseSubmitResult rejected{};rejected.generation=command.generation;send_phrase_status(rejected);return kResultOk;}
            PhraseWireBytes wire{};std::memcpy(wire.data(),data,wire.size());
            if(!decode_phrase_wire(wire,command.document)||command.document.generation!=command.generation){PhraseSubmitResult rejected{};rejected.generation=command.generation;send_phrase_status(rejected);return kResultOk;}
        }
        const auto result=phraseMailbox_.submit(command);
        if(result.status!=PhraseSubmitStatus::Rejected&&(command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Audition)){
            auto pending=state_.snapshot();
            pending.phrase=command.document;
            state_.request(pending);
        }
        send_phrase_status(result);return kResultOk;
    }
    tresult PLUGIN_API process(ProcessData& d) override {
        if(d.numSamples<0||d.numInputs!=0||d.numOutputs<0||d.numOutputs>1||(d.numOutputs&&!d.outputs))return kResultFalse;const int32 eventCount=d.inputEvents?d.inputEvents->getEventCount():0;if(eventCount<0||eventCount>4096)return kResultFalse;
        apply_pending();struct Publish{Processor& p;~Publish(){p.publish();}} publishGuard{*this};Cursors c{};
        if(d.inputParameterChanges){const auto n=d.inputParameterChanges->getParameterCount();if(n<0||n>4096)return kResultFalse;for(int32 i=0;i<n;++i){auto* q=d.inputParameterChanges->getParameterData(i);if(!q)continue;const auto id=q->getParameterId();if(id>=firstID&&id<firstID+count){const auto idx=id-firstID;if(c[idx].q)return kResultFalse;const auto points=q->getPointCount();if(points<0||points>4096)return kResultFalse;c[idx].init(q,d.numSamples);if(c[idx].malformed)return kResultFalse;}}}
        if(d.numSamples==0){if(eventCount!=0)return kResultFalse;return parameters(c,0,true)?kResultOk:kResultFalse;}EventCursor ev(d.inputEvents,d.numSamples);if(ev.malformed)return kResultFalse;
        if(d.numOutputs==0){engine_.begin_block();for(int32 i=0;i<d.numSamples;++i){if(!parameters(c,i)||!events(ev,i))return kResultFalse;(void)engine_.tick();}return kResultOk;}if(d.symbolicSampleSize==kSample32)return audio<Sample32>(d,c,ev);if(d.symbolicSampleSize==kSample64)return audio<Sample64>(d,c,ev);return kResultFalse;
    }
};

class LogosUIController;

class Controller final: public EditControllerEx1, public VSTGUI::VST3EditorDelegate {
    PhraseDocument current_=make_program_document(0);
    std::uint32_t generation_=1;
    std::array<PhraseDocument,4> presets_{};
    std::array<bool,4> presetValid_{{false,false,false,false}};
    std::string status_="Ready";
    std::vector<LogosUIController*> editors_;
    bool send_phrase(PhraseCommandKind kind);
    void sync_editors();
public:
    static FUnknown* create(void*){return static_cast<IEditController*>(new Controller);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        const auto r=EditControllerEx1::initialize(ctx);if(r!=kResultOk)return r;
        parameters.addParameter(STR16("Pitch (-24..24 st)"),nullptr,0,logosDefaults[0],ParameterInfo::kCanAutomate,firstID+0);
        parameters.addParameter(STR16("Speech rate"),nullptr,0,logosDefaults[1],ParameterInfo::kCanAutomate,firstID+1);
        parameters.addParameter(STR16("Whisper"),nullptr,0,logosDefaults[2],ParameterInfo::kCanAutomate,firstID+2);
        parameters.addParameter(STR16("Formant shift"),nullptr,0,logosDefaults[3],ParameterInfo::kCanAutomate,firstID+3);
        parameters.addParameter(STR16("Articulation"),nullptr,0,logosDefaults[4],ParameterInfo::kCanAutomate,firstID+4);
        auto* phrase=new StringListParameter(STR16("Phrase program"),firstID+5);phrase->appendString(STR16("Machine voice"));phrase->appendString(STR16("Hello world"));phrase->appendString(STR16("Word grows mouth"));phrase->appendString(STR16("Signal becomes song"));phrase->appendString(STR16("Artificial articulation"));phrase->appendString(STR16("Uncertain source"));phrase->appendString(STR16("Sound poetry"));phrase->appendString(STR16("Speak in circuits"));parameters.addParameter(phrase);
        parameters.addParameter(STR16("Gain"),nullptr,0,logosDefaults[6],ParameterInfo::kCanAutomate,firstID+6);return kResultOk;
    }
    tresult PLUGIN_API setComponentState(IBStream* stream) override {
        LogosProjectState p{};if(!read_logos_project(stream,p))return kResultFalse;
        current_=p.phrase;generation_=std::max(generation_,current_.generation);
        for(unsigned i=0;i<count;++i)setParamNormalized(firstID+i,p.patch[i]);status_="Project phrase restored";sync_editors();return kResultOk;
    }
    IPlugView* PLUGIN_API createView(const char* name) override {
        if(name&&std::strcmp(name,ViewType::kEditor)==0)return new VSTGUI::VST3Editor(this,"LogosEditor","logos.uidesc");
        return nullptr;
    }
    VSTGUI::IController* createSubController(VSTGUI::UTF8StringPtr name,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*) override;
    tresult PLUGIN_API notify(IMessage* message) override {
        if(!message)return kInvalidArgument;
        if(std::strcmp(message->getMessageID(),"MHAC.LogosPhrase.Status")!=0)return EditControllerEx1::notify(message);
        int64 statusValue=0,generationValue=0,superseded=0;auto* a=message->getAttributes();
        if(a->getInt("Status",statusValue)!=kResultOk||a->getInt("Generation",generationValue)!=kResultOk)return kResultFalse;
        (void)a->getInt("Superseded",superseded);
        const auto status=static_cast<PhraseSubmitStatus>(statusValue);
        if(status==PhraseSubmitStatus::Accepted)status_="Processor accepted generation "+std::to_string(generationValue);
        else if(status==PhraseSubmitStatus::Cancelled)status_="Cancellation accepted, generation "+std::to_string(generationValue);
        else if(status==PhraseSubmitStatus::Superseded)status_="Generation "+std::to_string(superseded)+" superseded by "+std::to_string(generationValue);
        else status_="Processor rejected generation "+std::to_string(generationValue);
        sync_editors();return kResultOk;
    }
    tresult PLUGIN_API getState(IBStream* stream) override {
        std::array<std::uint8_t,4+4+4*kPhraseWireBytes> bytes{};std::size_t o=0;bytes[o++]='L';bytes[o++]='G';bytes[o++]='C';bytes[o++]='2';
        for(bool v:presetValid_)bytes[o++]=v?1u:0u;
        for(std::size_t i=0;i<presets_.size();++i){const auto wire=encode_phrase_wire(presetValid_[i]?presets_[i]:make_program_document(0));std::copy(wire.begin(),wire.end(),bytes.begin()+static_cast<std::ptrdiff_t>(o));o+=wire.size();}
        return write_exact(stream,bytes.data(),static_cast<int32>(bytes.size()));
    }
    tresult PLUGIN_API setState(IBStream* stream) override {
        std::array<std::uint8_t,4+4+4*kPhraseWireBytes> bytes{};if(!read_exact(stream,bytes.data(),static_cast<int32>(bytes.size())))return kResultFalse;
        if(bytes[0]!='L'||bytes[1]!='G'||bytes[2]!='C'||bytes[3]!='2')return kResultFalse;std::size_t o=4;
        std::array<bool,4> valid{};for(auto& v:valid){if(bytes[o]>1)return kResultFalse;v=bytes[o++]!=0;}
        std::array<PhraseDocument,4> decoded{};
        for(std::size_t i=0;i<decoded.size();++i){PhraseWireBytes wire{};std::copy_n(bytes.begin()+static_cast<std::ptrdiff_t>(o),wire.size(),wire.begin());o+=wire.size();if(!decode_phrase_wire(wire,decoded[i]))return kResultFalse;}
        presets_=decoded;presetValid_=valid;status_="Phrase preset bank restored";sync_editors();return kResultOk;
    }
    bool compile_phrase(std::string_view text,std::string_view phonemes,bool loop,bool audition){
        const auto next=generation_+1;auto d=make_phrase_document(text,next,loop?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
        if(d.truncated){status_="Rejected: text/phoneme capacity exceeded";sync_editors();return false;}
        if(!phonemes.empty()){const auto parsed=apply_phone_sequence(phonemes,d);if(!parsed.accepted||parsed.truncated){status_="Rejected: invalid or over-capacity pronunciation override";sync_editors();return false;}}
        generation_=next;current_=d;
        if(current_.unsupported)status_="Compiled with "+std::to_string(current_.unsupported)+" unsupported source character(s) ignored";
        else status_="Compiled generation "+std::to_string(generation_);
        sync_editors();return send_phrase(audition?PhraseCommandKind::Audition:PhraseCommandKind::Apply);
    }
    bool edit_current(std::size_t index,std::uint16_t duration,std::int8_t stress,std::int16_t pitch){
        if(index>=current_.count){status_="Rejected: phoneme index out of range";sync_editors();return false;}
        current_.generation=++generation_;
        if(!edit_phone(current_,index,current_.phones[index],duration,stress,pitch)){status_="Rejected: duration/stress/pitch outside bounds";sync_editors();return false;}
        status_="Timeline edit generation "+std::to_string(generation_);sync_editors();return send_phrase(PhraseCommandKind::Apply);
    }
    bool cancel_phrase(){++generation_;status_="Cancellation requested";sync_editors();return send_phrase(PhraseCommandKind::Cancel);}
    bool save_preset(std::size_t slot){if(slot>=presets_.size()){status_="Rejected: preset slot must be 1-4";sync_editors();return false;}presets_[slot]=current_;presetValid_[slot]=true;status_="Saved phrase preset "+std::to_string(slot+1);sync_editors();return true;}
    bool load_preset(std::size_t slot){if(slot>=presets_.size()||!presetValid_[slot]){status_="Rejected: preset slot is empty";sync_editors();return false;}current_=presets_[slot];current_.generation=++generation_;status_="Loaded phrase preset "+std::to_string(slot+1);sync_editors();return send_phrase(PhraseCommandKind::Apply);}
    const PhraseDocument& current() const noexcept{return current_;}
    const std::string& status() const noexcept{return status_;}
    void add_editor(LogosUIController* e){editors_.push_back(e);}
    void remove_editor(LogosUIController* e){editors_.erase(std::remove(editors_.begin(),editors_.end(),e),editors_.end());}
};

enum UiTag:int32_t {kText=9001,kPhones=9002,kIndex=9003,kDuration=9004,kStress=9005,kPitch=9006,kPreset=9007,kApply=9010,kAudition=9011,kCancel=9012,kApplyPhone=9013,kSavePreset=9014,kLoadPreset=9015,kLoop=9016,kStatus=9090};

class LogosUIController final: public VSTGUI::IController {
    Controller* owner_;
    VSTGUI::CTextEdit* text_=nullptr;VSTGUI::CTextEdit* phones_=nullptr;VSTGUI::CTextEdit* index_=nullptr;VSTGUI::CTextEdit* duration_=nullptr;VSTGUI::CTextEdit* stress_=nullptr;VSTGUI::CTextEdit* pitch_=nullptr;VSTGUI::CTextEdit* preset_=nullptr;VSTGUI::CTextLabel* status_=nullptr;VSTGUI::CControl* loop_=nullptr;
    static bool parse_long(VSTGUI::CTextEdit* edit,long& value){if(!edit)return false;const char* p=edit->getText().data();if(!p)return false;char* end=nullptr;value=std::strtol(p,&end,10);return end&&end!=p&&*end=='\0';}
    std::string phone_string() const {
        std::string out;const auto& d=owner_->current();for(std::size_t i=0;i<d.count;++i){if(i)out.push_back(' ');const auto n=phone_name(d.phones[i]);out.append(n.data(),n.size());}return out;
    }
    void action(int32_t tag){
        const bool loop=loop_&&loop_->getValueNormalized()>.5f;
        if(tag==kApply||tag==kAudition){owner_->compile_phrase(text_?std::string_view(text_->getText().data()):std::string_view{},phones_?std::string_view(phones_->getText().data()):std::string_view{},loop,tag==kAudition);}
        else if(tag==kCancel)owner_->cancel_phrase();
        else if(tag==kApplyPhone){long idx=0,dur=0,stress=0,pitch=0;if(!parse_long(index_,idx)||!parse_long(duration_,dur)||!parse_long(stress_,stress)||!parse_long(pitch_,pitch)||idx<0||dur<0||stress<-128||stress>127||pitch<-32768||pitch>32767){return;}owner_->edit_current(static_cast<std::size_t>(idx),static_cast<std::uint16_t>(dur),static_cast<std::int8_t>(stress),static_cast<std::int16_t>(pitch));}
        else if(tag==kSavePreset||tag==kLoadPreset){long slot=0;if(!parse_long(preset_,slot)||slot<1)return;if(tag==kSavePreset)owner_->save_preset(static_cast<std::size_t>(slot-1));else owner_->load_preset(static_cast<std::size_t>(slot-1));}
    }
public:
    explicit LogosUIController(Controller* owner):owner_(owner){owner_->add_editor(this);}
    ~LogosUIController() override{owner_->remove_editor(this);}
    void valueChanged(VSTGUI::CControl* control) override {if(!control)return;const auto tag=control->getTag();if(tag>=kApply&&tag<=kLoadPreset&&control->getValueNormalized()>.5f)action(tag);}
    VSTGUI::CView* verifyView(VSTGUI::CView* view,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*) override {
        if(auto* edit=dynamic_cast<VSTGUI::CTextEdit*>(view)){switch(edit->getTag()){case kText:text_=edit;break;case kPhones:phones_=edit;break;case kIndex:index_=edit;break;case kDuration:duration_=edit;break;case kStress:stress_=edit;break;case kPitch:pitch_=edit;break;case kPreset:preset_=edit;break;default:break;}}
        if(auto* label=dynamic_cast<VSTGUI::CTextLabel*>(view);label&&label->getTag()==kStatus)status_=label;
        if(auto* control=dynamic_cast<VSTGUI::CControl*>(view);control&&control->getTag()==kLoop)loop_=control;
        sync();return view;
    }
    void sync(){
        const auto& d=owner_->current();
        if(text_)text_->setText(VSTGUI::UTF8String(d.text.data()));
        if(phones_)phones_->setText(VSTGUI::UTF8String(phone_string().c_str()));
        if(status_)status_->setText(VSTGUI::UTF8String(owner_->status().c_str()));
        if(loop_)loop_->setValueNormalized(d.mode==PhrasePlaybackMode::Loop?1.f:0.f);
        long idx=0;if(index_){long parsed=0;if(parse_long(index_,parsed)&&parsed>=0&&static_cast<std::size_t>(parsed)<d.count)idx=parsed;else index_->setText(VSTGUI::UTF8String("0"));}
        if(d.count&&static_cast<std::size_t>(idx)<d.count){const auto& p=d.performance[static_cast<std::size_t>(idx)];if(duration_)duration_->setText(VSTGUI::UTF8String(std::to_string(p.durationMs).c_str()));if(stress_)stress_->setText(VSTGUI::UTF8String(std::to_string(int(p.stress)).c_str()));if(pitch_)pitch_->setText(VSTGUI::UTF8String(std::to_string(p.pitchCents).c_str()));}
        if(preset_&&preset_->getText().empty())preset_->setText(VSTGUI::UTF8String("1"));
    }
};

bool Controller::send_phrase(PhraseCommandKind kind){
    if(auto message=owned(allocateMessage())){
        message->setMessageID("MHAC.LogosPhrase.Command");auto* a=message->getAttributes();a->setInt("Kind",static_cast<int64>(kind));a->setInt("Generation",generation_);
        PhraseWireBytes wire{};if(kind==PhraseCommandKind::Apply||kind==PhraseCommandKind::Audition){current_.generation=generation_;wire=encode_phrase_wire(current_);a->setBinary("Phrase",wire.data(),static_cast<uint32>(wire.size()));}
        if(sendMessage(message)==kResultOk)return true;
    }
    status_="Transport rejected: controller/processor connection unavailable";sync_editors();return false;
}
void Controller::sync_editors(){for(auto* e:editors_)if(e)e->sync();}
VSTGUI::IController* Controller::createSubController(VSTGUI::UTF8StringPtr name,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*) {
    if(name&&std::strcmp(name,"AuthoringController")==0)return new LogosUIController(this);return nullptr;
}}
BEGIN_FACTORY_DEF("MHAC","https://github.com/techrote/MachineHumanAudioCybersemiotics","")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC LOGOS",Vst::kDistributable,"Instrument|Synth","0.2.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC LOGOS Controller",0,"","0.2.0",kVstVersionString,Controller::create)
END_FACTORY
