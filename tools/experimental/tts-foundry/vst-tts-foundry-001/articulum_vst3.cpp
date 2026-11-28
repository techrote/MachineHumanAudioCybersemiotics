#include "vst_common.hpp"
#include "public.sdk/source/main/pluginfactory.h"
#include "vstgui/plugin-bindings/vst3editor.h"
#include "vstgui/lib/cdrawcontext.h"
#include "vstgui/lib/cview.h"
#include "vstgui/lib/controls/ctextedit.h"
#include "vstgui/lib/controls/ctextlabel.h"
#include "vstgui/lib/controls/cbuttons.h"
#include "vstgui/uidescription/icontroller.h"
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstring>
#include <string>
#include <vector>

using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
using namespace mhac::tts;
using namespace mhac::tts::vst;
const FUID processorID(0x5F86D4A1,0xC7284A91,0xB8C12F7D,0xE09A6354);
const FUID controllerID(0xD21A8E90,0x63CF4B10,0x9A287E5B,0x4471C2DF);
constexpr ParamID firstID=2200;
constexpr unsigned count=7;

bool read_articulum_project(IBStream* stream,ArticulumProjectState& project){
    std::array<std::uint8_t,4> magic{};
    if(!read_exact(stream,magic.data(),4)) return false;
    if(magic==std::array<std::uint8_t,4>{{'A','R','0','1'}}){
        StateBytes<7> bytes{};
        std::copy(magic.begin(),magic.end(),bytes.begin());
        if(!read_exact(stream,bytes.data()+4,static_cast<int32>(bytes.size()-4))) return false;
        ArticulumPatch patch{};
        if(!decode_articulum(bytes,patch)) return false;
        project=articulum_project_from_legacy(patch);
        return true;
    }
    if(magic==std::array<std::uint8_t,4>{{'A','R','0','2'}}){
        ArticulumProjectBytesV2 bytes{};
        std::copy(magic.begin(),magic.end(),bytes.begin());
        if(!read_exact(stream,bytes.data()+4,static_cast<int32>(bytes.size()-4))) return false;
        return decode_articulum_project_v2(bytes,project);
    }
    if(magic==std::array<std::uint8_t,4>{{'A','R','0','3'}}){
        ArticulumProjectBytes bytes{};
        std::copy(magic.begin(),magic.end(),bytes.begin());
        if(!read_exact(stream,bytes.data()+4,static_cast<int32>(bytes.size()-4))) return false;
        return decode_articulum_project(bytes,project);
    }
    return false;
}
tresult write_articulum_project(IBStream* stream,const ArticulumProjectState& project){
    const auto bytes=encode_articulum_project(project);
    return write_exact(stream,bytes.data(),static_cast<int32>(bytes.size()));
}

class Processor final: public AudioEffect {
    Articulum engine_{};
    ArticulumProjectState project_=articulum_project_defaults();
    mhac::mainline::StateBridge<ArticulumProjectState> state_{project_};
    MonoNotePriority<32> notes_{};
    ArticulationMailbox articulationMailbox_{};
    std::atomic<bool> lifecycleReset_{false};
    double sr_=48000.0;

    void apply_project(const ArticulumProjectState& p) noexcept {
        project_=p;
        engine_.set_parameters(articulum_parameters(project_.patch));
        if(project_.automatic) (void)engine_.set_articulation_plan(project_.plan);
        else engine_.clear_articulation_plan();
    }
    bool apply_parameter(unsigned i,ParamValue v) noexcept {
        if(i>=count||!std::isfinite(v)||v<0.0||v>1.0) return false;
        project_.patch[i]=static_cast<float>(v);
        engine_.set_parameters(articulum_parameters(project_.patch));
        return true;
    }
    void apply_pending() noexcept {
        const bool reset=lifecycleReset_.exchange(false,std::memory_order_acq_rel);
        if(reset){
            notes_.clear();
            engine_.reset();
            ArticulationCommand ignored{};
            if(articulationMailbox_.consume(ignored)) articulationMailbox_.mark_applied(ignored.generation);
        }
        ArticulumProjectState p{};
        if(state_.take(p)) apply_project(p);
        if(!reset){
            ArticulationCommand command{};
            if(articulationMailbox_.consume(command)){
                if(command.kind==PhraseCommandKind::Cancel){
                    project_.automatic=false;
                    notes_.clear();
                    engine_.clear_articulation_plan();
                    engine_.note_off();
                }else{
                    project_.phrase=command.phrase;
                    project_.plan=command.plan;
                    project_.automatic=true;
                    if(command.kind==PhraseCommandKind::Apply&&notes_.active_count()==0) engine_.note_off();
                    (void)engine_.set_articulation_plan(project_.plan);
                    if(command.kind==PhraseCommandKind::Audition){
                        notes_.clear();
                        engine_.note_on(60.0,.84,true);
                    }
                }
                articulationMailbox_.mark_applied(command.generation);
            }
        }
    }
    void publish() noexcept {state_.publish(project_);}
    void send_plan_status(const PhraseSubmitResult& result){
        if(auto message=owned(allocateMessage())){
            message->setMessageID("MHAC.ArticulumPlan.Status");
            auto* a=message->getAttributes();
            a->setInt("Status",static_cast<int64>(result.status));
            a->setInt("Generation",result.generation);
            a->setInt("Superseded",result.supersededGeneration);
            (void)sendMessage(message);
        }
    }

    using Cursors=std::array<ParamCursor,count>;
    bool parameters(Cursors& c,int32 sample,bool flush=false) noexcept {
        for(unsigned i=0;i<count;++i){
            if(c[i].malformed) return false;
            while(c[i].pending&&(flush||c[i].offset<=sample)){
                if(!apply_parameter(i,c[i].value)) return false;
                c[i].next();
                if(c[i].malformed) return false;
            }
        }
        return true;
    }
    bool events(EventCursor& e,int32 sample) noexcept {
        if(e.malformed) return false;
        while(e.pending&&e.event.sampleOffset<=sample){
            if(e.event.busIndex!=0) return false;
            if(e.event.type==Event::kNoteOnEvent){
                if(!notes_.note_on(e.event.noteOn,engine_)) return false;
            }else if(e.event.type==Event::kNoteOffEvent){
                if(!notes_.note_off(e.event.noteOff,engine_)) return false;
            }
            e.next();
            if(e.malformed) return false;
        }
        return true;
    }
    template<class T> tresult audio(ProcessData& d,Cursors& c,EventCursor& ev){
        auto& bus=d.outputs[0];
        auto* info=getAudioOutput(0);
        if(!info) return kResultFalse;
        const int32 channels=bus.numChannels;
        if(channels<0||channels>2) return kResultFalse;
        T** out=nullptr;
        if constexpr(std::is_same_v<T,Sample32>) out=bus.channelBuffers32;
        else out=bus.channelBuffers64;
        std::array<T*,2> ptr{};
        uint64 silence=channels?((uint64(1)<<channels)-1):0;
        for(int32 ch=0;ch<channels;++ch){
            if(info->isActive()&&(!out||!out[ch])) return kResultFalse;
            if(out) ptr[ch]=out[ch];
            if(!info->isActive()&&ptr[ch]) std::fill_n(ptr[ch],d.numSamples,T(0));
        }
        engine_.begin_block();
        for(int32 i=0;i<d.numSamples;++i){
            if(!parameters(c,i)||!events(ev,i)) return kResultFalse;
            const T y=static_cast<T>(engine_.tick());
            for(int32 ch=0;ch<channels;++ch){
                if(info->isActive()&&ptr[ch]){
                    ptr[ch][i]=y;
                    if(y!=T(0)) silence&=~(uint64(1)<<ch);
                }
            }
        }
        bus.silenceFlags=silence;
        return kResultOk;
    }
public:
    Processor(){setControllerClass(controllerID);apply_project(project_);}
    static FUnknown* create(void*){return static_cast<IAudioProcessor*>(new Processor);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        const auto r=AudioEffect::initialize(ctx);
        if(r!=kResultOk) return r;
        addAudioOutput(STR16("Output"),SpeakerArr::kStereo);
        addEventInput(STR16("Notes"),16);
        return kResultOk;
    }
    tresult PLUGIN_API setBusArrangements(SpeakerArrangement* in,int32 ni,SpeakerArrangement* out,int32 no) override {
        if(ni!=0||no!=1||!out||(out[0]!=SpeakerArr::kMono&&out[0]!=SpeakerArr::kStereo)) return kResultFalse;
        return AudioEffect::setBusArrangements(in,ni,out,no);
    }
    tresult PLUGIN_API canProcessSampleSize(int32 size) override {return size==kSample32||size==kSample64?kResultTrue:kResultFalse;}
    tresult PLUGIN_API setupProcessing(ProcessSetup& setup) override {
        if(!valid_rate(setup.sampleRate)) return kResultFalse;
        const auto r=AudioEffect::setupProcessing(setup);
        if(r==kResultOk){
            sr_=setup.sampleRate;
            notes_.clear();
            if(!engine_.prepare(sr_)) return kResultFalse;
            apply_pending();
            apply_project(project_);
            publish();
        }
        return r;
    }
    tresult PLUGIN_API setActive(TBool active) override {
        const auto r=AudioEffect::setActive(active);
        if(r==kResultOk){
            apply_pending();
            notes_.clear();
            engine_.reset();
            apply_project(project_);
            publish();
        }
        return r;
    }
    tresult PLUGIN_API setProcessing(TBool active) override {
        if(!active){notes_.clear();engine_.reset();}
        return kResultOk;
    }
    uint32 PLUGIN_API getLatencySamples() override {return engine_.latency_samples();}
    uint32 PLUGIN_API getTailSamples() override {return engine_.tail_samples();}
    tresult PLUGIN_API setState(IBStream* stream) override {
        ArticulumProjectState p{};
        if(!read_articulum_project(stream,p)) return kResultFalse;
        state_.request(p);
        lifecycleReset_.store(true,std::memory_order_release);
        return kResultOk;
    }
    tresult PLUGIN_API getState(IBStream* stream) override {return write_articulum_project(stream,state_.snapshot());}
    tresult PLUGIN_API notify(IMessage* message) override {
        if(!message) return kInvalidArgument;
        if(std::strcmp(message->getMessageID(),"MHAC.ArticulumPlan.Command")!=0) return AudioEffect::notify(message);
        int64 kindValue=-1,generationValue=0;
        auto* a=message->getAttributes();
        if(a->getInt("Kind",kindValue)!=kResultOk||a->getInt("Generation",generationValue)!=kResultOk||generationValue<=0||generationValue>0xffffffffll){
            PhraseSubmitResult rejected{};
            send_plan_status(rejected);
            return kResultOk;
        }
        ArticulationCommand command{};
        command.kind=static_cast<PhraseCommandKind>(kindValue);
        command.generation=static_cast<std::uint32_t>(generationValue);
        if(command.kind==PhraseCommandKind::Apply||command.kind==PhraseCommandKind::Audition){
            const void* phraseData=nullptr;
            const void* planData=nullptr;
            uint32 phraseBytes=0,planBytes=0;
            if(a->getBinary("Phrase",phraseData,phraseBytes)!=kResultOk||!phraseData||phraseBytes!=kPhraseWireBytes||
               a->getBinary("Plan",planData,planBytes)!=kResultOk||!planData||planBytes!=kArticulationWireBytes){
                PhraseSubmitResult rejected{};
                rejected.generation=command.generation;
                send_plan_status(rejected);
                return kResultOk;
            }
            PhraseWireBytes phraseWire{};
            ArticulationWireBytes planWire{};
            std::memcpy(phraseWire.data(),phraseData,phraseWire.size());
            std::memcpy(planWire.data(),planData,planWire.size());
            if(!decode_phrase_wire(phraseWire,command.phrase)||
               !decode_articulation_wire(planWire,command.plan)||
               command.phrase.generation!=command.generation||
               command.plan.generation!=command.generation){
                PhraseSubmitResult rejected{};
                rejected.generation=command.generation;
                send_plan_status(rejected);
                return kResultOk;
            }
        }
        const auto result=articulationMailbox_.submit(command);
        if(result.status!=PhraseSubmitStatus::Rejected){
            auto pending=state_.snapshot();
            if(command.kind==PhraseCommandKind::Cancel){
                pending.automatic=false;
            }else{
                pending.phrase=command.phrase;
                pending.plan=command.plan;
                pending.automatic=true;
            }
            state_.request(pending);
        }
        send_plan_status(result);
        return kResultOk;
    }
    tresult PLUGIN_API process(ProcessData& d) override {
        if(d.numSamples<0||d.numInputs!=0||d.numOutputs<0||d.numOutputs>1||(d.numOutputs&&!d.outputs)) return kResultFalse;
        const int32 eventCount=d.inputEvents?d.inputEvents->getEventCount():0;
        if(eventCount<0||eventCount>4096) return kResultFalse;
        apply_pending();
        struct Publish{Processor& p;~Publish(){p.publish();}} publishGuard{*this};
        Cursors c{};
        if(d.inputParameterChanges){
            const auto n=d.inputParameterChanges->getParameterCount();
            if(n<0||n>4096) return kResultFalse;
            for(int32 i=0;i<n;++i){
                auto* q=d.inputParameterChanges->getParameterData(i);
                if(!q) continue;
                const auto id=q->getParameterId();
                if(id>=firstID&&id<firstID+count){
                    const auto idx=id-firstID;
                    if(c[idx].q) return kResultFalse;
                    const auto points=q->getPointCount();
                    if(points<0||points>4096) return kResultFalse;
                    c[idx].init(q,d.numSamples);
                    if(c[idx].malformed) return kResultFalse;
                }
            }
        }
        if(d.numSamples==0){
            if(eventCount!=0) return kResultFalse;
            return parameters(c,0,true)?kResultOk:kResultFalse;
        }
        EventCursor ev(d.inputEvents,d.numSamples);
        if(ev.malformed) return kResultFalse;
        if(d.numOutputs==0){
            engine_.begin_block();
            for(int32 i=0;i<d.numSamples;++i){
                if(!parameters(c,i)||!events(ev,i)) return kResultFalse;
                (void)engine_.tick();
            }
            return kResultOk;
        }
        if(d.symbolicSampleSize==kSample32) return audio<Sample32>(d,c,ev);
        if(d.symbolicSampleSize==kSample64) return audio<Sample64>(d,c,ev);
        return kResultFalse;
    }
};

class ArticulumUIController;
class TractView;

class Controller final: public EditControllerEx1, public VSTGUI::VST3EditorDelegate {
    PhraseDocument current_=make_program_document(0);
    ArticulationPlan plan_=plan_articulation(current_);
    std::uint32_t generation_=1;
    std::string status_="Manual tract mode";
    std::vector<ArticulumUIController*> editors_;
    bool send_plan(PhraseCommandKind kind);
    void sync_editors();
public:
    static FUnknown* create(void*){return static_cast<IEditController*>(new Controller);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        const auto r=EditControllerEx1::initialize(ctx);
        if(r!=kResultOk) return r;
        parameters.addParameter(STR16("Tongue front/back"),nullptr,0,articulumDefaults[0],ParameterInfo::kCanAutomate,firstID+0);
        parameters.addParameter(STR16("Tongue height"),nullptr,0,articulumDefaults[1],ParameterInfo::kCanAutomate,firstID+1);
        parameters.addParameter(STR16("Lip round"),nullptr,0,articulumDefaults[2],ParameterInfo::kCanAutomate,firstID+2);
        parameters.addParameter(STR16("Aspiration"),nullptr,0,articulumDefaults[3],ParameterInfo::kCanAutomate,firstID+3);
        parameters.addParameter(STR16("Nasal coupling"),nullptr,0,articulumDefaults[4],ParameterInfo::kCanAutomate,firstID+4);
        parameters.addParameter(STR16("Pitch (-24..24 st)"),nullptr,0,articulumDefaults[5],ParameterInfo::kCanAutomate,firstID+5);
        parameters.addParameter(STR16("Gain"),nullptr,0,articulumDefaults[6],ParameterInfo::kCanAutomate,firstID+6);
        return kResultOk;
    }
    tresult PLUGIN_API setComponentState(IBStream* stream) override {
        ArticulumProjectState p{};
        if(!read_articulum_project(stream,p)) return kResultFalse;
        current_=p.phrase;
        plan_=p.plan;
        generation_=std::max(generation_,current_.generation);
        for(unsigned i=0;i<count;++i) setParamNormalized(firstID+i,p.patch[i]);
        status_=p.automatic?"Authored articulation restored":"Manual tract state restored";
        sync_editors();
        return kResultOk;
    }
    IPlugView* PLUGIN_API createView(const char* name) override {
        if(name&&std::strcmp(name,ViewType::kEditor)==0) return new VSTGUI::VST3Editor(this,"ArticulumEditor","articulum.uidesc");
        return nullptr;
    }
    VSTGUI::CView* createCustomView(VSTGUI::UTF8StringPtr name,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*) override;
    VSTGUI::IController* createSubController(VSTGUI::UTF8StringPtr name,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*) override;
    tresult PLUGIN_API notify(IMessage* message) override {
        if(!message) return kInvalidArgument;
        if(std::strcmp(message->getMessageID(),"MHAC.ArticulumPlan.Status")!=0) return EditControllerEx1::notify(message);
        int64 statusValue=0,generationValue=0,superseded=0;
        auto* a=message->getAttributes();
        if(a->getInt("Status",statusValue)!=kResultOk||a->getInt("Generation",generationValue)!=kResultOk) return kResultFalse;
        (void)a->getInt("Superseded",superseded);
        const auto status=static_cast<PhraseSubmitStatus>(statusValue);
        if(status==PhraseSubmitStatus::Accepted) status_="Processor accepted articulation generation "+std::to_string(generationValue);
        else if(status==PhraseSubmitStatus::Cancelled) status_="Manual tract mode restored";
        else if(status==PhraseSubmitStatus::Superseded) status_="Articulation generation "+std::to_string(superseded)+" superseded by "+std::to_string(generationValue);
        else status_="Processor rejected articulation generation "+std::to_string(generationValue);
        sync_editors();
        return kResultOk;
    }
    bool compile_plan(std::string_view text,std::string_view phonemes,bool loop,bool audition){
        const auto next=generation_+1;
        auto phrase=make_phrase_document(text,next,loop?PhrasePlaybackMode::Loop:PhrasePlaybackMode::OneShot);
        if(phrase.truncated){status_="Rejected: text/phoneme capacity exceeded";sync_editors();return false;}
        if(!phonemes.empty()){
            const auto parsed=apply_phone_sequence(phonemes,phrase);
            if(!parsed.accepted||parsed.truncated){status_="Rejected: invalid pronunciation override";sync_editors();return false;}
        }
        auto plan=plan_articulation(phrase);
        if(!plan.valid()){status_="Rejected: articulation planner produced invalid trajectory";sync_editors();return false;}
        generation_=next;
        current_=phrase;
        plan_=plan;
        if(current_.unsupported) status_="Planned with "+std::to_string(current_.unsupported)+" unsupported source character(s) ignored";
        else status_="Planned articulation generation "+std::to_string(generation_);
        sync_editors();
        return send_plan(audition?PhraseCommandKind::Audition:PhraseCommandKind::Apply);
    }
    bool cancel_plan(){
        ++generation_;
        status_="Manual tract mode requested";
        sync_editors();
        return send_plan(PhraseCommandKind::Cancel);
    }
    void begin_manual(){
        (void)cancel_plan();
        beginEdit(firstID+0);
        beginEdit(firstID+1);
    }
    void perform_manual(double front,double height){
        front=std::clamp(front,0.0,1.0);
        height=std::clamp(height,0.0,1.0);
        setParamNormalized(firstID+0,front);
        setParamNormalized(firstID+1,height);
        performEdit(firstID+0,front);
        performEdit(firstID+1,height);
    }
    void end_manual(){
        endEdit(firstID+0);
        endEdit(firstID+1);
        status_="Manual tract geometry edited";
        sync_editors();
    }
    const PhraseDocument& current() const noexcept {return current_;}
    const ArticulationPlan& plan() const noexcept {return plan_;}
    const std::string& status() const noexcept {return status_;}
    void add_editor(ArticulumUIController* e){editors_.push_back(e);}
    void remove_editor(ArticulumUIController* e){editors_.erase(std::remove(editors_.begin(),editors_.end(),e),editors_.end());}
};

class TractView final: public VSTGUI::CView {
    Controller* owner_;
    bool dragging_=false;
    void move(const VSTGUI::CPoint& where){
        const auto r=getViewSize();
        const double w=std::max(1.0,r.getWidth());
        const double h=std::max(1.0,r.getHeight());
        const double front=std::clamp((where.x-r.left)/w,0.0,1.0);
        const double height=std::clamp(1.0-(where.y-r.top)/h,0.0,1.0);
        owner_->perform_manual(front,height);
        invalid();
    }
public:
    explicit TractView(Controller* owner):VSTGUI::CView(VSTGUI::CRect(0,0,100,100)),owner_(owner){}
    void draw(VSTGUI::CDrawContext* context) override {
        const auto r=getViewSize();
        context->setFillColor(VSTGUI::CColor(24,27,33,255));
        context->drawRect(r,VSTGUI::kDrawFilled);
        const double front=owner_->getParamNormalized(firstID+0);
        const double height=owner_->getParamNormalized(firstID+1);
        const double lip=owner_->getParamNormalized(firstID+2);
        const double center=5.0+front*14.0;
        const double depth=.78*height;
        const double step=r.getWidth()/24.0;
        const double mid=(r.top+r.bottom)*.5;
        for(std::size_t i=0;i<24;++i){
            const double d=(double(i)-center)/3.5;
            double area=std::max(.16,1.0-depth*std::exp(-.5*d*d));
            if(i==23) area=std::max(.12,1.0-.72*lip);
            else if(i==22) area=std::max(.16,1.0-.48*lip);
            else if(i==21) area=std::max(.20,1.0-.28*lip);
            const double radius=std::sqrt(area)*.38*r.getHeight();
            VSTGUI::CRect section(r.left+double(i)*step+1.0,mid-radius,r.left+double(i+1)*step-1.0,mid+radius);
            context->setFillColor(VSTGUI::CColor(75,165,230,210));
            context->drawRect(section,VSTGUI::kDrawFilled);
        }
        setDirty(false);
    }
    VSTGUI::CMouseEventResult onMouseDown(VSTGUI::CPoint& where,const VSTGUI::CButtonState& buttons) override {
        if(!buttons.isLeftButton()) return VSTGUI::kMouseEventNotHandled;
        dragging_=true;
        owner_->begin_manual();
        move(where);
        return VSTGUI::kMouseEventHandled;
    }
    VSTGUI::CMouseEventResult onMouseMoved(VSTGUI::CPoint& where,const VSTGUI::CButtonState&) override {
        if(!dragging_) return VSTGUI::kMouseEventNotHandled;
        move(where);
        return VSTGUI::kMouseEventHandled;
    }
    VSTGUI::CMouseEventResult onMouseUp(VSTGUI::CPoint&,const VSTGUI::CButtonState&) override {
        if(!dragging_) return VSTGUI::kMouseEventNotHandled;
        dragging_=false;
        owner_->end_manual();
        return VSTGUI::kMouseEventHandled;
    }
};

enum ArtUiTag:int32_t {kArtText=9201,kArtPhones=9202,kArtApply=9210,kArtAudition=9211,kArtCancel=9212,kArtLoop=9213,kArtStatus=9290};

class ArticulumUIController final: public VSTGUI::IController {
    Controller* owner_;
    VSTGUI::CTextEdit* text_=nullptr;
    VSTGUI::CTextEdit* phones_=nullptr;
    VSTGUI::CTextLabel* status_=nullptr;
    VSTGUI::CControl* loop_=nullptr;
    std::string phone_string() const {
        std::string out;
        const auto& d=owner_->current();
        for(std::size_t i=0;i<d.count;++i){
            if(i) out.push_back(' ');
            const auto n=phone_name(d.phones[i]);
            out.append(n.data(),n.size());
        }
        return out;
    }
public:
    explicit ArticulumUIController(Controller* owner):owner_(owner){owner_->add_editor(this);}
    ~ArticulumUIController() override {owner_->remove_editor(this);}
    void valueChanged(VSTGUI::CControl* control) override {
        if(!control||control->getValueNormalized()<=.5f) return;
        const auto tag=control->getTag();
        if(tag==kArtApply||tag==kArtAudition){
            const bool loop=loop_&&loop_->getValueNormalized()>.5f;
            owner_->compile_plan(text_?std::string_view(text_->getText().data()):std::string_view{},phones_?std::string_view(phones_->getText().data()):std::string_view{},loop,tag==kArtAudition);
        }else if(tag==kArtCancel) owner_->cancel_plan();
    }
    VSTGUI::CView* verifyView(VSTGUI::CView* view,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*) override {
        if(auto* edit=dynamic_cast<VSTGUI::CTextEdit*>(view)){
            if(edit->getTag()==kArtText) text_=edit;
            else if(edit->getTag()==kArtPhones) phones_=edit;
        }
        if(auto* label=dynamic_cast<VSTGUI::CTextLabel*>(view);label&&label->getTag()==kArtStatus) status_=label;
        if(auto* control=dynamic_cast<VSTGUI::CControl*>(view);control&&control->getTag()==kArtLoop) loop_=control;
        sync();
        return view;
    }
    void sync(){
        const auto& d=owner_->current();
        if(text_) text_->setText(VSTGUI::UTF8String(d.text.data()));
        if(phones_) phones_->setText(VSTGUI::UTF8String(phone_string().c_str()));
        if(status_) status_->setText(VSTGUI::UTF8String(owner_->status().c_str()));
        if(loop_) loop_->setValueNormalized(d.mode==PhrasePlaybackMode::Loop?1.f:0.f);
    }
};

bool Controller::send_plan(PhraseCommandKind kind){
    if(auto message=owned(allocateMessage())){
        message->setMessageID("MHAC.ArticulumPlan.Command");
        auto* a=message->getAttributes();
        a->setInt("Kind",static_cast<int64>(kind));
        a->setInt("Generation",generation_);
        if(kind==PhraseCommandKind::Apply||kind==PhraseCommandKind::Audition){
            current_.generation=generation_;
            plan_.generation=generation_;
            const auto phraseWire=encode_phrase_wire(current_);
            const auto planWire=encode_articulation_wire(plan_);
            a->setBinary("Phrase",phraseWire.data(),static_cast<uint32>(phraseWire.size()));
            a->setBinary("Plan",planWire.data(),static_cast<uint32>(planWire.size()));
        }
        if(sendMessage(message)==kResultOk) return true;
    }
    status_="Transport rejected: controller/processor connection unavailable";
    sync_editors();
    return false;
}
void Controller::sync_editors(){for(auto* e:editors_) if(e) e->sync();}
VSTGUI::CView* Controller::createCustomView(VSTGUI::UTF8StringPtr name,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*){
    if(name&&std::strcmp(name,"TractView")==0) return new TractView(this);
    return nullptr;
}
VSTGUI::IController* Controller::createSubController(VSTGUI::UTF8StringPtr name,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*){
    if(name&&std::strcmp(name,"ArticulationController")==0) return new ArticulumUIController(this);
    return nullptr;
}
}
BEGIN_FACTORY_DEF("MHAC","https://github.com/techrote/MachineHumanAudioCybersemiotics","")
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC ARTICULUM",Vst::kDistributable,"Instrument|Synth","0.2.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC ARTICULUM Controller",0,"","0.2.0",kVstVersionString,Controller::create)
END_FACTORY
