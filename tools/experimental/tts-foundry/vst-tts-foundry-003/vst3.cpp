#include "plugin_state.hpp"
#include "public.sdk/source/vst/vstaudioeffect.h"
#include "public.sdk/source/vst/vsteditcontroller.h"
#include "public.sdk/source/main/pluginfactory.h"
#include "pluginterfaces/base/ibstream.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstparameterchanges.h"
#include "pluginterfaces/vst/ivstprocesscontext.h"
#include "vstgui/plugin-bindings/vst3editor.h"
#include "vstgui/lib/controls/ctextedit.h"
#include "vstgui/lib/controls/ctextlabel.h"
#include "vstgui/lib/controls/cbuttons.h"
#include "vstgui/uidescription/icontroller.h"
#include <mutex>
#include <type_traits>

using namespace Steinberg;
using namespace Steinberg::Vst;
namespace {
using namespace mhac::tts::foundry3;
using VstEvent=Steinberg::Vst::Event;
#ifdef MHAC_SEMANTIC
using Traits=SemanticTraits;
const FUID processorID(0xC69FD176,0x98464E02,0xB871A2C3,0x5169DF04);
const FUID controllerID(0x5A9C7E13,0xA12D4F09,0xB4C38D1E,0x76F25AA9);
constexpr ParamID firstID=2400;
constexpr const char* resource="semantic.uidesc";
#else
using Traits=PolyTraits;
const FUID processorID(0x83E0A7C1,0xF9B54D62,0xA149EC7D,0x40A3D8B6);
const FUID controllerID(0x2D6BE914,0x715C48AD,0x91FEA2B7,0xC08356E2);
constexpr ParamID firstID=2300;
constexpr const char* resource="polyphoneme.uidesc";
#endif
constexpr unsigned paramCount=4;
constexpr const char* commandID="MHAC.Foundry003.Command";
constexpr const char* receiptID="MHAC.Foundry003.Receipt";
static_assert(std::atomic<double>::is_always_lock_free,"x64 lock-free parameters required");

bool read_exact(IBStream* s,void* p,int32 size) {
    int32 got=0;return s&&s->read(p,size,&got)==kResultOk&&got==size;
}
bool read_bytes(IBStream* s,Bytes& b) {
    std::array<std::uint8_t,8> header{};
    if(!read_exact(s,header.data(),8)||header[0]!='F'||header[1]!='V'||header[2]!='0'||header[3]!='1')return false;
    std::uint32_t size=0;for(unsigned i=0;i<4;++i)size|=std::uint32_t(header[4+i])<<(8*i);
    if(size<32||size>maxStateBytes-8)return false;
    b.assign(header.begin(),header.end());b.resize(8+size);
    if(!read_exact(s,b.data()+8,static_cast<int32>(size)))return false;
    // The host supplies the component-state chunk, not an enclosing preset.
    // MemoryStream and EOF-capable host streams may report false at EOF.
    std::uint8_t trailing=0;int32 got=0;
    (void)s->read(&trailing,1,&got);
    return got==0;
}
tresult write_bytes(IBStream* s,const Bytes& b) {
    if(!s||b.empty()||b.size()>maxStateBytes)return kResultFalse;
    int32 written=0;const auto size=static_cast<int32>(b.size());
    return s->write(const_cast<std::uint8_t*>(b.data()),size,&written)==kResultOk&&written==size?kResultOk:kResultFalse;
}
struct Cursor {
    IParamValueQueue* q=nullptr;
    int32 count=0,index=0,offset=0;
    double value=0;
    bool pending=false;
    bool next() {
        pending=index<count;
        return !pending||q->getPoint(index++,offset,value)==kResultTrue;
    }
    bool init(IParamValueQueue* queue,int32 frames) {
        q=queue;count=q->getPointCount();
        if(count<0||count>4096)return false;
        int32 last=-1;
        for(int32 i=0;i<count;++i) {
            int32 at=0;double v=0;
            if(q->getPoint(i,at,v)!=kResultTrue||at<0||(frames==0?at!=0:at>=frames)||
               at<last||!mhac::tts::foundry3::in(v,0,1))return false;
            last=at;
        }
        return next();
    }
};
struct EventRead {
    IEventList* list=nullptr;int32 count=0,index=0;
    VstEvent event{};bool pending=false;
    bool next() {
        pending=index<count;
        return !pending||list->getEvent(index++,event)==kResultOk;
    }
    bool init(IEventList* events,int32 frames) {
        list=events;count=list?list->getEventCount():0;
        if(count<0||count>4096)return false;
        int32 last=-1;
        for(int32 i=0;i<count;++i) {
            VstEvent e{};
            if(list->getEvent(i,e)!=kResultOk||e.sampleOffset<0||e.sampleOffset>=frames||
               e.sampleOffset<last||e.busIndex!=0)return false;
            last=e.sampleOffset;
            if(e.type==VstEvent::kNoteOnEvent) {
                const auto& n=e.noteOn;
                if(n.channel<0||n.channel>15||n.pitch<0||n.pitch>127||n.noteId<-1||
                   !mhac::tts::foundry3::in(n.velocity,0,1)||!std::isfinite(n.tuning))return false;
            }
            if(e.type==VstEvent::kNoteOffEvent) {
                const auto& n=e.noteOff;
                if(n.channel<0||n.channel>15||n.pitch<0||n.pitch>127||n.noteId<-1||
                   !mhac::tts::foundry3::in(n.velocity,0,1)||!std::isfinite(n.tuning))return false;
            }
        }
        return next();
    }
};
struct TriggerNotes {
    std::array<Identity,32> keys{};
    unsigned count=0;
    void clear() noexcept {count=0;}
    void erase(unsigned i) noexcept {
        for(unsigned j=i+1;j<count;++j)keys[j-1]=keys[j];
        --count;
    }
    void press(Identity k) noexcept {
        if(k.id>=0)for(unsigned i=0;i<count;++i)if(same(k,keys[i])){erase(i);break;}
        if(count==keys.size())erase(0);
        keys[count++]=k;
    }
    bool release(Identity k) noexcept {
        for(unsigned i=0;i<count;++i)if(same(k,keys[i])){erase(i);return true;}
        return false;
    }
};
template<class T> class ProcessorT final:public AudioEffect {
    using Author=typename T::Author;
    using Prepared=typename T::Plan;
    static constexpr bool poly=std::is_same_v<T,PolyTraits>;
    typename T::Engine engine_{};
    // Only non-audio host/UI calls take this mutex. Audio consumes a fully
    // prepared immutable packet and reads/writes lock-free scalar automation.
    std::mutex authorMutex_;
    PluginState<T> authored_{};
    PlanMailbox<Packet<Prepared>> mailbox_{};
    std::uint32_t epoch_=0,restoreEpoch_=0;
    std::uint32_t restoredEpoch_=0; // audio-owned
    ParameterSnapshot saved_{};
    std::array<double,paramCount> runtime_{{.8,0,0,0}};
    std::atomic<double> sampleRate_{48000};
    double tempo_=120;
    TriggerNotes notes_{};
    bool transport_=false,positionValid_=false,transportSuppressed_=false;
    int64 expectedPosition_=0;
    int midiTranspose_=0;
    bool publish_locked(const PluginState<T>& proposed,Action action,bool restore,std::uint32_t* superseded=nullptr) {
        if(epoch_==std::numeric_limits<std::uint32_t>::max())return false;
        auto packet=std::make_unique<Packet<Prepared>>();
        if(!T::compile(proposed.author,sampleRate_.load(std::memory_order_relaxed),packet->plan))return false;
        packet->epoch=++epoch_;
        packet->action=action;
        if(restore)restoreEpoch_=packet->epoch;
        packet->restoreEpoch=restoreEpoch_;
        packet->params=proposed.params;
        authored_=proposed;
        const auto* displaced=mailbox_.publish(*packet);
        if(superseded)*superseded=displaced?displaced->epoch:0;
        return true;
    }
    PluginState<T> snapshot_locked() {
        auto s=authored_;
        const auto saved=saved_.read();
        if(saved.restoreEpoch>=restoreEpoch_)s.params=saved.params;
        return s;
    }
    void reset_runtime() noexcept {
        if constexpr(poly)engine_.reset();else engine_.cancel();
        notes_.clear();midiTranspose_=0;transport_=false;positionValid_=false;transportSuppressed_=false;
    }
    void stop_notes() noexcept {
        if constexpr(poly)engine_.all_notes_off();else engine_.cancel();
        notes_.clear();midiTranspose_=0;
    }
    void set_expression() noexcept {
        (void)engine_.set_tempo(tempo_,runtime_[2]>=.5);
        if constexpr(!poly)(void)engine_.set_transpose(std::clamp(24*runtime_[1]+midiTranspose_,-48.,48.));
    }
    void start_score() noexcept {
        reset_runtime();set_expression();
        if constexpr(poly) {
            for(unsigned i=0;i<engine_.lane_count();++i)
                (void)engine_.note_on({static_cast<std::int32_t>(i+2000000000u),15,static_cast<std::uint8_t>(55+i*3),true},i,.82);
        } else engine_.play();
    }
    void adopt() noexcept {
        const auto* p=mailbox_.consume();
        if(!p)return;
        reset_runtime();engine_.replace_prepared(p->plan);
        if(p->restoreEpoch>restoredEpoch_) {
            runtime_=p->params;
            restoredEpoch_=p->restoreEpoch;
        }
        set_expression();
        transportSuppressed_=p->action==Action::Cancel;
        if(p->action==Action::Audition)start_score();
        // The coherent save snapshot is published at block/flush completion.
    }
    void transport_context(const ProcessData& d) noexcept {
        auto* c=d.processContext;
        tempo_=c&&(c->state&ProcessContext::kTempoValid)&&mhac::tts::foundry3::in(c->tempo,30,480)?c->tempo:120;
        set_expression();
        const bool play=c&&runtime_[3]>=.5&&(c->state&ProcessContext::kPlaying);
        if(play) {
            if(transportSuppressed_)return;
            const bool jump=positionValid_&&expectedPosition_!=c->projectTimeSamples;
            if(!transport_||jump)start_score();
            transport_=true;
            positionValid_=c->projectTimeSamples<=std::numeric_limits<int64>::max()-d.numSamples;
            if(positionValid_)expectedPosition_=c->projectTimeSamples+d.numSamples;
        } else {
            if(transport_)stop_notes();
            transport_=false;positionValid_=false;transportSuppressed_=false;
        }
    }
    void note_event(const VstEvent& e) noexcept {
        if(e.type!=VstEvent::kNoteOnEvent&&e.type!=VstEvent::kNoteOffEvent)return;
        const bool on=e.type==VstEvent::kNoteOnEvent&&e.noteOn.velocity>0;
        Identity key{};
        if(e.type==VstEvent::kNoteOnEvent)key={e.noteOn.noteId,static_cast<std::uint8_t>(e.noteOn.channel),static_cast<std::uint8_t>(e.noteOn.pitch)};
        else key={e.noteOff.noteId,static_cast<std::uint8_t>(e.noteOff.channel),static_cast<std::uint8_t>(e.noteOff.pitch)};
        if constexpr(poly) {
            if(on) {
                const auto lanes=engine_.lane_count();if(!lanes)return;
                const unsigned lane=key.channel?key.channel%lanes:std::min(lanes-1,static_cast<unsigned>(std::lround(runtime_[1]*(lanes-1))));
                (void)engine_.note_on(key,lane,e.noteOn.velocity);
            } else (void)engine_.note_off(key);
        } else {
            if(on) {notes_.press(key);midiTranspose_=int(key.pitch)-60;set_expression();engine_.play();}
            else if(notes_.release(key)) {
                if(!notes_.count) {if(!transport_)engine_.cancel();midiTranspose_=0;}
                else midiTranspose_=int(notes_.keys[notes_.count-1].pitch)-60;
                set_expression();
            }
        }
    }
    bool automate(std::array<Cursor,paramCount>& cursors,int32 frame) noexcept {
        for(unsigned i=0;i<paramCount;++i) {
            auto& c=cursors[i];
            while(c.pending&&c.offset<=frame) {
                runtime_[i]=c.value;
                if(!c.next())return false;
                if(i==1||i==2)set_expression();
            }
        }
        return true;
    }
    template<class Sample> tresult audio(ProcessData& d,std::array<Cursor,paramCount>& cursors,EventRead& events) {
        Sample** buffers=nullptr;int32 channels=0;bool enabled=false;
        if(d.numOutputs) {
            auto& bus=d.outputs[0];channels=bus.numChannels;
            if(channels<0||channels>2)return kResultFalse;
            auto* info=getAudioOutput(0);if(!info)return kResultFalse;
            enabled=info->isActive();
            if constexpr(std::is_same_v<Sample,Sample32>)buffers=bus.channelBuffers32;else buffers=bus.channelBuffers64;
            if(enabled)for(int32 ch=0;ch<channels;++ch)if(!buffers||!buffers[ch])return kResultFalse;
        }
        uint64 silence=channels?((uint64(1)<<channels)-1):0;
        for(int32 frame=0;frame<d.numSamples;++frame) {
            if(!automate(cursors,frame))return kResultFalse;
            while(events.pending&&events.event.sampleOffset<=frame) {
                note_event(events.event);if(!events.next())return kResultFalse;
            }
            auto x=engine_.tick();x.l*=runtime_[0];x.r*=runtime_[0];
            if(buffers)for(int32 ch=0;ch<channels;++ch)if(buffers[ch]) {
                const auto y=enabled?static_cast<Sample>(channels==1?(x.l+x.r)*.5:ch==0?x.l:x.r):Sample(0);
                buffers[ch][frame]=y;if(y!=0)silence&=~(uint64(1)<<ch);
            }
        }
        if(d.numOutputs)d.outputs[0].silenceFlags=silence;
        return kResultOk;
    }
    void receipt(int64 status,std::uint32_t generation,std::uint32_t superseded) {
        if(auto msg=owned(allocateMessage())) {
            msg->setMessageID(receiptID);auto* a=msg->getAttributes();
            a->setInt("Status",status);a->setInt("Generation",generation);a->setInt("SupersededEpoch",superseded);
            (void)sendMessage(msg);
        }
    }
public:
    ProcessorT() {
        setControllerClass(controllerID);
        processContextRequirements.needTempo().needTransportState().needProjectTimeMusic();
        (void)publish_locked(authored_,Action::Apply,true);
    }
    static FUnknown* create(void*){return static_cast<IAudioProcessor*>(new ProcessorT);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        const auto r=AudioEffect::initialize(ctx);if(r!=kResultOk)return r;
        addAudioOutput(STR16("Output"),SpeakerArr::kStereo);addEventInput(STR16("Notes"),16);return kResultOk;
    }
    tresult PLUGIN_API setBusArrangements(SpeakerArrangement* in,int32 ni,SpeakerArrangement* out,int32 no) override {
        if(ni!=0||no!=1||!out||(out[0]!=SpeakerArr::kMono&&out[0]!=SpeakerArr::kStereo))return kResultFalse;
        return AudioEffect::setBusArrangements(in,ni,out,no);
    }
    tresult PLUGIN_API canProcessSampleSize(int32 size) override{return size==kSample32||size==kSample64?kResultTrue:kResultFalse;}
    tresult PLUGIN_API setupProcessing(ProcessSetup& setup) override {
        if(!rate_ok(setup.sampleRate)||setup.maxSamplesPerBlock<=0)return kResultFalse;
        const auto r=AudioEffect::setupProcessing(setup);if(r!=kResultOk)return r;
        std::lock_guard<std::mutex> lock(authorMutex_);
        const auto old=sampleRate_.exchange(setup.sampleRate,std::memory_order_acq_rel);
        auto s=snapshot_locked();
        if(!publish_locked(s,Action::Apply,true)){sampleRate_.store(old);return kResultFalse;}
        return kResultOk;
    }
    tresult PLUGIN_API setActive(TBool active) override {
        const auto r=AudioEffect::setActive(active);if(r==kResultOk)reset_runtime();return r;
    }
    tresult PLUGIN_API setProcessing(TBool active) override {
        if(!active)reset_runtime();
        return kResultOk;
    }
    uint32 PLUGIN_API getLatencySamples() override{return 0;}
    uint32 PLUGIN_API getTailSamples() override{return poly?static_cast<uint32>(std::ceil(sampleRate_.load()*.02)):0;}
    tresult PLUGIN_API getState(IBStream* s) override {
        std::lock_guard<std::mutex> lock(authorMutex_);return write_bytes(s,encode_plugin(snapshot_locked()));
    }
    tresult PLUGIN_API setState(IBStream* stream) override {
        Bytes b;PluginState<T> s{};
        if(!read_bytes(stream,b)||!decode_plugin(b,s))return kResultFalse;
        std::lock_guard<std::mutex> lock(authorMutex_);
        return publish_locked(s,Action::Apply,true)?kResultOk:kResultFalse;
    }
    tresult PLUGIN_API notify(IMessage* msg) override {
        if(!msg||!msg->getMessageID())return kInvalidArgument;
        if(std::strcmp(msg->getMessageID(),commandID)!=0)return AudioEffect::notify(msg);
        auto* a=msg->getAttributes();int64 kind=-1;
        if(!a||a->getInt("Action",kind)!=kResultOk||kind<0||kind>2){receipt(1,0,0);return kResultOk;}
        int64 status=1;std::uint32_t gen=0,superseded=0;
        {
            std::lock_guard<std::mutex> lock(authorMutex_);
            auto s=snapshot_locked();
            if(kind==static_cast<int64>(Action::Cancel)) {
                gen=s.author.generation;
                if(publish_locked(s,Action::Cancel,false))status=3;
            } else {
                const void* data=nullptr;uint32 size=0;Author candidate{};
                if(a->getBinary("Author",data,size)==kResultOk&&data&&size<=maxStateBytes) {
                    const auto* p=static_cast<const std::uint8_t*>(data);
                    Bytes bytes(p,p+size);
                    if(T::decode(bytes,candidate)) {
                        gen=candidate.generation;
                        if(gen>s.author.generation) {
                            s.author=std::move(candidate);
                            if(publish_locked(s,static_cast<Action>(kind),false,&superseded))
                                status=superseded?2:0;
                        }
                    }
                }
            }
        }
        receipt(status,gen,superseded);return kResultOk;
    }
    tresult PLUGIN_API process(ProcessData& d) override {
        if(d.numSamples<0||d.numSamples>processSetup.maxSamplesPerBlock||d.numInputs!=0||
           d.numOutputs<0||d.numOutputs>1||(d.numOutputs&&!d.outputs)||
           (d.symbolicSampleSize!=kSample32&&d.symbolicSampleSize!=kSample64))return kResultFalse;
        std::array<Cursor,paramCount> cursors{};
        if(d.inputParameterChanges) {
            const auto n=d.inputParameterChanges->getParameterCount();
            if(n<0||n>4096)return kResultFalse;
            for(int32 i=0;i<n;++i) {
                auto* q=d.inputParameterChanges->getParameterData(i);if(!q)continue;
                const auto id=q->getParameterId();
                if(id>=firstID&&id<firstID+paramCount) {
                    auto& c=cursors[id-firstID];if(c.q||!c.init(q,d.numSamples))return kResultFalse;
                }
            }
        }
        EventRead events{};if(!events.init(d.inputEvents,d.numSamples))return kResultFalse;
        adopt();
        tresult result=kResultFalse;
        // Sample-zero transport automation applies to this block; later
        // transport toggles take effect at the next block boundary.
        if(automate(cursors,0)) {
            if(!d.numSamples)result=kResultOk;
            else {
                transport_context(d);
                result=d.symbolicSampleSize==kSample32?audio<Sample32>(d,cursors,events):audio<Sample64>(d,cursors,events);
            }
        }
        saved_.publish({runtime_,restoredEpoch_});
        return result;
    }
};
using Processor=ProcessorT<Traits>;

template<class T> class EditorUI;
template<class T> class ControllerT final:public EditControllerEx1,public VSTGUI::VST3EditorDelegate {
    friend class EditorUI<T>;
    static constexpr bool poly=std::is_same_v<T,PolyTraits>;
    using Author=typename T::Author;
    Author current_=T::defaults(),pending_=T::defaults();
    bool waiting_=false;
    std::string status_="Ready: edit, then Apply or Audition";
    std::vector<EditorUI<T>*> editors_;
    void sync() {for(auto* e:editors_)if(e)e->sync();}
    bool send(Action action,std::string_view command) {
        if(waiting_){status_="Previous edit awaiting processor receipt";sync();return false;}
        auto candidate=current_;
        if(action!=Action::Cancel) {
            if(command.empty()) {
                if(candidate.generation==std::numeric_limits<std::uint32_t>::max()){status_="Generation exhausted";sync();return false;}
                ++candidate.generation;
            } else if(!edit_command(candidate,command,status_)){sync();return false;}
        }
        if(auto msg=owned(allocateMessage())) {
            msg->setMessageID(commandID);auto* a=msg->getAttributes();
            a->setInt("Action",static_cast<int64>(action));
            auto bytes=T::encode(candidate);
            if(action!=Action::Cancel&&bytes.empty()){status_="State encoding refused";sync();return false;}
            if(action!=Action::Cancel)a->setBinary("Author",bytes.data(),static_cast<uint32>(bytes.size()));
            pending_=candidate;waiting_=true;
            if(sendMessage(msg)==kResultOk){sync();return true;}
            waiting_=false;
        }
        status_="Controller transport unavailable";sync();return false;
    }
public:
    static FUnknown* create(void*){return static_cast<IEditController*>(new ControllerT);}
    tresult PLUGIN_API initialize(FUnknown* ctx) override {
        const auto r=EditControllerEx1::initialize(ctx);if(r!=kResultOk)return r;
        parameters.addParameter(STR16("Master gain"),nullptr,0,.8,ParameterInfo::kCanAutomate,firstID);
        if constexpr(poly)parameters.addParameter(STR16("MIDI channel 1 lane"),nullptr,7,0,ParameterInfo::kCanAutomate,firstID+1);
        else parameters.addParameter(STR16("Pitch shift +0..24 st"),nullptr,0,0,ParameterInfo::kCanAutomate,firstID+1);
        parameters.addParameter(STR16("Tempo sync"),nullptr,1,0,ParameterInfo::kCanAutomate,firstID+2);
        parameters.addParameter(STR16("Transport restart"),nullptr,1,0,ParameterInfo::kCanAutomate,firstID+3);
        return kResultOk;
    }
    tresult PLUGIN_API setComponentState(IBStream* stream) override {
        Bytes b;PluginState<T> s{};
        if(!read_bytes(stream,b)||!decode_plugin(b,s))return kResultFalse;
        current_=std::move(s.author);waiting_=false;
        for(unsigned i=0;i<paramCount;++i)setParamNormalized(firstID+i,s.params[i]);
        status_="Restored authored generation "+std::to_string(current_.generation);sync();return kResultOk;
    }
    tresult PLUGIN_API notify(IMessage* msg) override {
        if(!msg||!msg->getMessageID())return kInvalidArgument;
        if(std::strcmp(msg->getMessageID(),receiptID)!=0)return EditControllerEx1::notify(msg);
        int64 status=-1,gen=0,old=0;auto* a=msg->getAttributes();
        if(!a||a->getInt("Status",status)!=kResultOk||a->getInt("Generation",gen)!=kResultOk)return kResultFalse;
        (void)a->getInt("SupersededEpoch",old);
        if((status==0||status==2)&&waiting_&&gen==pending_.generation) {
            current_=pending_;status_="Accepted generation "+std::to_string(gen);
            if(status==2)status_+="; superseded pending epoch "+std::to_string(old);
        } else if(status==3)status_="Cancellation accepted";
        else status_="Processor rejected edit";
        waiting_=false;sync();return kResultOk;
    }
    IPlugView* PLUGIN_API createView(const char* name) override {
        if(name&&std::strcmp(name,ViewType::kEditor)==0)return new VSTGUI::VST3Editor(this,"FoundryEditor",resource);
        return nullptr;
    }
    VSTGUI::IController* createSubController(VSTGUI::UTF8StringPtr name,const VSTGUI::IUIDescription*,VSTGUI::VST3Editor*) override {
        if(name&&std::strcmp(name,"AuthoringController")==0)return new EditorUI<T>(this);
        return nullptr;
    }
};
template<class T> class EditorUI final:public VSTGUI::IController {
    static constexpr bool poly=std::is_same_v<T,PolyTraits>;
    ControllerT<T>* owner_;
    VSTGUI::CTextEdit* command_=nullptr;
    VSTGUI::CTextLabel* status_=nullptr;
    std::array<VSTGUI::CTextLabel*,8> rows_{};
    unsigned page_=0,lane_=0,phone_=0,phonePage_=0;
    std::uint32_t eventID_=0;
    VSTGUI::CTextLabel* selection_=nullptr;
    std::array<VSTGUI::CTextButton*,8> selectRows_{},phoneBlocks_{};
    unsigned selected_event() const {
        if constexpr(!poly) {
            const auto& s=owner_->current_;
            unsigned found=eventCapacity;
            if(!eventID_)return found;
            for(unsigned i=0;i<s.count;++i)if(s.events[i].id==eventID_) {
                if(found!=eventCapacity)return eventCapacity;
                found=i;
            }
            return found;
        }
        return eventCapacity;
    }
    void workshop_command(const std::string& cmd) {owner_->send(Action::Apply,cmd);}
public:
    explicit EditorUI(ControllerT<T>* owner):owner_(owner){owner_->editors_.push_back(this);}
    ~EditorUI() override {
        auto& v=owner_->editors_;v.erase(std::remove(v.begin(),v.end(),this),v.end());
    }
    void valueChanged(VSTGUI::CControl* control) override {
        if(!control||control->getValueNormalized()<=.5f)return;
        const auto tag=control->getTag();
        if(tag==9013){if(page_)--page_;sync();return;}
        if(tag==9014){if(page_<3)++page_;sync();return;}
        if(tag>=9300&&tag<9308) {
            const unsigned row=static_cast<unsigned>(tag-9300);
            if constexpr(poly) {
                if(row<owner_->current_.count){lane_=row;phone_=0;phonePage_=0;}
            } else {
                const unsigned index=row+page_*8;
                if(index<owner_->current_.count)eventID_=owner_->current_.events[index].id;
            }
            sync();return;
        }
        if(tag>=9360&&tag<9364) {
            workshop_command("preset "+std::to_string(tag-9356));return;
        }
        if constexpr(poly) {
            const auto& s=owner_->current_;
            if(lane_<s.count) {
                const auto& phrase=s.lanes[lane_].phrase;
                if(tag>=9320&&tag<9328) {
                    const unsigned index=phonePage_*8+static_cast<unsigned>(tag-9320);
                    if(index<phrase.count)phone_=index;
                    sync();return;
                }
                if(tag==9340||tag==9341) {
                    if(tag==9340&&phonePage_)--phonePage_;
                    if(tag==9341&&(phonePage_+1)*8<phrase.count)++phonePage_;
                    phone_=phonePage_*8;sync();return;
                }
                if(tag>=9350&&tag<=9359&&phone_<phrase.count) {
                    const std::array<const char*,10> ops{{"duration -20","duration 20","left","right",
                       "reverse","repeat","pitch -100","pitch 100","stress -10","stress 10"}};
                    const bool reverseLane=tag==9354;
                    workshop_command("slice "+std::to_string(lane_)+" "+std::to_string(reverseLane?0u:phone_)+" "+
                      std::to_string(reverseLane?static_cast<unsigned>(phrase.count):1u)+" "+
                      ops[static_cast<unsigned>(tag-9350)]);
                    return;
                }
            }
        } else {
            if(tag>=9350&&tag<=9354) {
                const auto& s=owner_->current_;const auto index=selected_event();
                if(index<s.count) {
                    const auto& e=s.events[index];
                    if(tag==9350||tag==9351) {
                        const int ms=std::clamp(static_cast<int>(std::min(e.atMs,std::uint32_t{60000}))+(tag==9350?-100:100),0,60000);
                        workshop_command("retime "+std::to_string(e.id)+" "+std::to_string(ms));
                    } else if(tag==9352&&e.source<s.roleCount) {
                        workshop_command("style "+std::to_string(e.source)+" "+
                            std::to_string((static_cast<unsigned>(s.roles[e.source].style)+1)%6));
                    } else if(tag==9353) workshop_command("remove "+std::to_string(index));
                    else if(tag==9354) owner_->send(Action::Audition,{});
                }
                return;
            }
        }
        if(tag!=9010&&tag!=9011&&tag!=9012)return;
        const char* raw=command_?command_->getText().data():nullptr;
        const std::string cmd=raw?raw:"";
        if(owner_->send(tag==9010?Action::Apply:tag==9011?Action::Audition:Action::Cancel,
                       tag==9012?std::string_view{}:std::string_view(cmd))) {
            if(command_)command_->setText(VSTGUI::UTF8String(""));
        }
    }
    VSTGUI::CView* verifyView(VSTGUI::CView* view,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*) override {
        if(auto* e=dynamic_cast<VSTGUI::CTextEdit*>(view);e&&e->getTag()==9001)command_=e;
        if(auto* b=dynamic_cast<VSTGUI::CTextButton*>(view)) {
            const auto tag=b->getTag();
            if(tag>=9300&&tag<9308)selectRows_[static_cast<unsigned>(tag-9300)]=b;
            if(tag>=9320&&tag<9328)phoneBlocks_[static_cast<unsigned>(tag-9320)]=b;
        }
        if(auto* l=dynamic_cast<VSTGUI::CTextLabel*>(view)) {
            const auto tag=l->getTag();
            if(tag==9090)status_=l;
            if(tag==9390)selection_=l;
            if(tag>=9200&&tag<9208)rows_[static_cast<unsigned>(tag-9200)]=l;
        }
        sync();return view;
    }
    void sync() {
        const auto& s=owner_->current_;
        std::unique_ptr<Dialogue> compiled;
        if constexpr(!poly) {
            compiled=std::make_unique<Dialogue>();
            if(!compile_dialogue(s,48000,*compiled))compiled.reset();
        }
        if(status_)status_->setText(VSTGUI::UTF8String(owner_->status_.c_str()));
        for(unsigned i=0;i<selectRows_.size();++i)if(selectRows_[i]) {
            const unsigned index=poly?i:i+page_*8;
            std::string label="-";
            if(index<s.count) {
                if constexpr(poly)label=(index==lane_?"> ":"")+std::to_string(index+1);
                else label=(s.events[index].id==eventID_?"> #":"#")+std::to_string(s.events[index].id);
            }
            selectRows_[i]->setTitle(VSTGUI::UTF8String(label.c_str()));
        }
        std::string detail="Select an authored row";
        if constexpr(poly) {
            if(lane_>=s.count)lane_=0;
            if(lane_<s.count) {
                const auto& lane=s.lanes[lane_];const auto& p=lane.phrase;
                if(phone_>=p.count)phone_=0;
                if(phonePage_*8>=p.count)phonePage_=0;
                if(phone_<p.count) {
                    const auto& f=p.performance[phone_];
                    detail="Lane "+std::to_string(lane_+1)+" | unit "+std::to_string(phone_+1)+
                        " / "+std::to_string(p.count)+" | "+std::string(mhac::tts::phone_name(p.phones[phone_]))+
                        " | "+std::to_string(f.durationMs)+" ms | stress "+std::to_string(f.stress)+
                        " | pitch "+std::to_string(f.pitchCents)+" cents | page "+std::to_string(phonePage_+1);
                }
                for(unsigned i=0;i<phoneBlocks_.size();++i)if(phoneBlocks_[i]) {
                    const unsigned j=phonePage_*8+i;std::string label="-";
                    if(j<p.count) {
                        label=(j==phone_?"> ":"")+std::string(mhac::tts::phone_name(p.phones[j]))+
                              " "+std::to_string(p.performance[j].durationMs)+"ms";
                    }
                    phoneBlocks_[i]->setTitle(VSTGUI::UTF8String(label.c_str()));
                }
            }
        } else {
            const auto i=selected_event();
            if(i<s.count) {
                const auto& e=s.events[i];
                detail=row_summary(s,i,compiled.get());
                if(e.source<s.roleCount) {
                    constexpr std::array<const char*,6> styles{{"spoken","melodic","breathy","rhythmic","abstract","cue"}};
                    detail+=" | style "+std::string(styles[static_cast<unsigned>(s.roles[e.source].style)]);
                }
                if(compiled&&i<compiled->receiptCount) {
                    const auto decision=compiled->receipts[i].decision;
                    if(decision==Decision::Unresolved)detail+=" | no earlier eligible target";
                    if(decision==Decision::Rejected)detail+=" | compiler refused event";
                }
            }
        }
        if(selection_)selection_->setText(VSTGUI::UTF8String(detail.c_str()));
        for(unsigned i=0;i<rows_.size();++i)if(rows_[i]) {
            std::string value;
            if constexpr(poly)value=row_summary(s,i);
            else value=row_summary(s,i+page_*8,compiled.get());
            rows_[i]->setText(VSTGUI::UTF8String(value.c_str()));
        }
    }
};
using Controller=ControllerT<Traits>;
}
BEGIN_FACTORY_DEF("MHAC","https://github.com/techrote/MachineHumanAudioCybersemiotics","")
#ifdef MHAC_SEMANTIC
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC SEMANTIC VOICES",Vst::kDistributable,"Instrument|Synth","0.1.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC SEMANTIC VOICES Controller",0,"","0.1.0",kVstVersionString,Controller::create)
#else
DEF_CLASS2(INLINE_UID_FROM_FUID(processorID),PClassInfo::kManyInstances,kVstAudioEffectClass,"MHAC POLYPHONEME",Vst::kDistributable,"Instrument|Synth","0.1.0",kVstVersionString,Processor::create)
DEF_CLASS2(INLINE_UID_FROM_FUID(controllerID),PClassInfo::kManyInstances,kVstComponentControllerClass,"MHAC POLYPHONEME Controller",0,"","0.1.0",kVstVersionString,Controller::create)
#endif
END_FACTORY
