#include "plugin_state.hpp"
#include "runtime_controls.hpp"
#include "workshop_timeline.hpp"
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
#include "vstgui/uidescription/uiattributes.h"
#include "vstgui/lib/cdrawcontext.h"
#include "vstgui/lib/cfont.h"
#include <functional>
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
            if(e.type==VstEvent::kPolyPressureEvent) {
                const auto& n=e.polyPressure;
                if(n.channel<0||n.channel>15||n.pitch<0||n.pitch>127||n.noteId<-1||
                   !mhac::tts::foundry3::in(n.pressure,0,1))return false;
            }
        }
        return next();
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
    MusicContinuity musicContinuity_{};
    MasterGainRamp masterGain_{};
    double midiTranspose_=0;
    bool publish_locked(const PluginState<T>& proposed,Action action,bool restore,std::uint32_t* superseded=nullptr,unsigned auditionLane=capacity) {
        if(epoch_==std::numeric_limits<std::uint32_t>::max())return false;
        auto packet=std::make_unique<Packet<Prepared>>();
        if(!T::compile(proposed.author,sampleRate_.load(std::memory_order_relaxed),packet->plan))return false;
        packet->epoch=++epoch_;
        packet->action=action;packet->auditionLane=auditionLane;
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
        musicContinuity_.reset();
    }
    void stop_notes() noexcept {
        if constexpr(poly)engine_.all_notes_off();else engine_.release();
        notes_.clear();midiTranspose_=0;
    }
    void set_expression() noexcept {
        (void)engine_.set_tempo(tempo_,runtime_[2]>=.5);
        if constexpr(!poly)(void)engine_.set_transpose(std::clamp(24*runtime_[1]+midiTranspose_,-48.,48.));
    }
    void start_score(unsigned auditionLane=capacity,double elapsed=0) noexcept {
        reset_runtime();set_expression();
        if constexpr(poly) {
            for(unsigned i=0;i<engine_.lane_count();++i)if(auditionLane==capacity||auditionLane==i)
                (void)engine_.note_on({static_cast<std::int32_t>(i+2000000000u),15,static_cast<std::uint8_t>(55+i*3),true},i,.82,elapsed);
        } else engine_.play_at(elapsed);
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
        if(p->action==Action::PreviewLane){start_score(p->auditionLane);transportSuppressed_=true;}
        // The coherent save snapshot is published at block/flush completion.
    }
    void transport_context(const ProcessData& d) noexcept {
        auto* c=d.processContext;
        const bool tempoValid=c&&(c->state&ProcessContext::kTempoValid)&&mhac::tts::foundry3::in(c->tempo,30,480);
        tempo_=tempoValid?c->tempo:120;
        set_expression();
        const bool play=c&&runtime_[3]>=.5&&(c->state&ProcessContext::kPlaying);
        if(play) {
            if(transportSuppressed_){musicContinuity_.reset();return;}
            const auto sr=sampleRate_.load(std::memory_order_relaxed);
            const bool musicValid=runtime_[2]>=.5&&tempoValid&&(c->state&ProcessContext::kProjectTimeMusicValid);
            const double music=musicValid?c->projectTimeMusic:0;
            const bool musicJump=musicContinuity_.jump(musicValid,music,tempo_,sr);
            const bool jump=positionValid_&&expectedPosition_!=c->projectTimeSamples;
            if(!transport_||jump||musicJump) {
                // Authored time has an explicit project-zero origin.
                // Tempo-synchronised material uses 120-BPM reference beats;
                // without valid musical position do not invent a tempo map.
                double elapsed=0;
                if(runtime_[2]>=.5) {
                    if((c->state&ProcessContext::kProjectTimeMusicValid)&&std::isfinite(c->projectTimeMusic)) {
                        const double reference=c->projectTimeMusic*sampleRate_.load(std::memory_order_relaxed)*.5;
                        if(std::isfinite(reference))elapsed=std::max(0.0,reference);
                    }
                } else elapsed=std::max(0.0,static_cast<double>(c->projectTimeSamples));
                start_score(capacity,elapsed);
            }
            transport_=true;
            positionValid_=c->projectTimeSamples<=std::numeric_limits<int64>::max()-d.numSamples;
            if(positionValid_)expectedPosition_=c->projectTimeSamples+d.numSamples;
            // start_score resets runtime, so anchor only after any restart.
            musicContinuity_.observe(musicValid,music,tempo_,sr,d.numSamples);
        } else {
            if(transport_)stop_notes();
            transport_=false;positionValid_=false;transportSuppressed_=false;
            musicContinuity_.reset();
        }
    }
    void note_event(const VstEvent& e) noexcept {
        if(e.type==VstEvent::kPolyPressureEvent) {
            if constexpr(poly) {
                const auto& n=e.polyPressure;
                (void)engine_.note_pressure({n.noteId,static_cast<std::uint8_t>(n.channel),static_cast<std::uint8_t>(n.pitch)},n.pressure);
            }
            return; // SEMANTIC VOICES has no per-voice pressure mapping.
        }
        if(e.type!=VstEvent::kNoteOnEvent&&e.type!=VstEvent::kNoteOffEvent)return;
        const bool on=e.type==VstEvent::kNoteOnEvent&&e.noteOn.velocity>0;
        Identity key{};
        if(e.type==VstEvent::kNoteOnEvent)key={e.noteOn.noteId,static_cast<std::uint8_t>(e.noteOn.channel),static_cast<std::uint8_t>(e.noteOn.pitch)};
        else key={e.noteOff.noteId,static_cast<std::uint8_t>(e.noteOff.channel),static_cast<std::uint8_t>(e.noteOff.pitch)};
        if constexpr(poly) {
            if(on) {
                const auto lanes=engine_.lane_count();if(!lanes)return;
                const unsigned lane=key.channel?key.channel%lanes:std::min(lanes-1,static_cast<unsigned>(std::lround(runtime_[1]*(lanes-1))));
                (void)engine_.note_on(key,lane,e.noteOn.velocity,0,e.noteOn.tuning);
            } else (void)engine_.note_off(key);
        } else {
            if(on) {notes_.press(key,e.noteOn.tuning);midiTranspose_=notes_.latest_transpose();set_expression();engine_.play();}
            else if(notes_.release(key)) {
                if(notes_.empty()&&!transport_)engine_.release();
                midiTranspose_=notes_.latest_transpose();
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
            auto x=engine_.tick();const auto gain=masterGain_.tick(runtime_[0]);x.l*=gain;x.r*=gain;
            if(buffers)for(int32 ch=0;ch<channels;++ch)if(buffers[ch]) {
                const auto y=enabled?static_cast<Sample>(channels==1?(x.l+x.r)*.5:ch==0?x.l:x.r):Sample(0);
                buffers[ch][frame]=y;if(y!=0)silence&=~(uint64(1)<<ch);
            }
        }
        if(d.numOutputs)d.outputs[0].silenceFlags=silence;
        return kResultOk;
    }
    void receipt(int64 status,std::uint32_t generation,std::uint32_t superseded,int64 request) {
        if(auto msg=owned(allocateMessage())) {
            msg->setMessageID(receiptID);auto* a=msg->getAttributes();
            a->setInt("Status",status);a->setInt("Generation",generation);a->setInt("SupersededEpoch",superseded);a->setInt("Request",request);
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
        masterGain_.configure(setup.sampleRate);
        return kResultOk;
    }
    tresult PLUGIN_API setActive(TBool active) override {
        const auto r=AudioEffect::setActive(active);if(r==kResultOk){reset_runtime();masterGain_.reset();}return r;
    }
    tresult PLUGIN_API setProcessing(TBool active) override {
        if(!active){reset_runtime();masterGain_.reset();}
        return kResultOk;
    }
    uint32 PLUGIN_API getLatencySamples() override{return 0;}
    uint32 PLUGIN_API getTailSamples() override{return static_cast<uint32>(std::ceil(sampleRate_.load()*(poly?.02:declickSeconds)));}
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
        auto* a=msg->getAttributes();int64 kind=-1,request=0;
        if(a)(void)a->getInt("Request",request);
        if(!a||a->getInt("Action",kind)!=kResultOk||kind<0||kind>3){receipt(1,0,0,request);return kResultOk;}
        int64 status=1;std::uint32_t gen=0,superseded=0;
        {
            std::lock_guard<std::mutex> lock(authorMutex_);
            auto s=snapshot_locked();
            if(kind==static_cast<int64>(Action::Cancel)) {
                gen=s.author.generation;
                if(publish_locked(s,Action::Cancel,false))status=3;
            } else if(kind==static_cast<int64>(Action::PreviewLane)) {
                gen=s.author.generation;
                if constexpr(poly) {
                    int64 lane=-1,expected=-1;
                    if(a->getInt("Lane",lane)==kResultOk&&a->getInt("Generation",expected)==kResultOk&&
                       expected==gen&&lane>=0&&lane<static_cast<int64>(s.author.count)&&
                       publish_locked(s,Action::PreviewLane,false,&superseded,static_cast<unsigned>(lane)))
                        status=superseded?2:0;
                }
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
        receipt(status,gen,superseded,request);return kResultOk;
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
    int64 nextRequest_=0,pendingRequest_=0;
    std::uint64_t viewRevision_=1;
    Action pendingAction_=Action::Apply;
    EditHistory<Author> history_;
    HistoryStep pendingHistory_=HistoryStep::None;
    std::string status_="Ready: edit, then Apply or Audition";
    std::vector<EditorUI<T>*> editors_;
    void sync() {for(auto* e:editors_)if(e)e->sync();}
    bool submit(Action action,const Author& candidate,HistoryStep history,unsigned auditionLane=capacity) {
        if(waiting_){status_="Previous edit awaiting processor receipt";sync();return false;}
        if(nextRequest_==std::numeric_limits<int64>::max()){status_="Request identity exhausted";sync();return false;}
        if(auto msg=owned(allocateMessage())) {
            msg->setMessageID(commandID);auto* a=msg->getAttributes();
            if(!a)return false;
            const bool hasAuthor=action==Action::Apply||action==Action::Audition;
            auto bytes=hasAuthor?T::encode(candidate):Bytes{};
            if(hasAuthor&&bytes.empty()){status_="State encoding refused";sync();return false;}
            const auto request=++nextRequest_;
            if(a->setInt("Action",static_cast<int64>(action))!=kResultOk||
               a->setInt("Request",request)!=kResultOk||
               (hasAuthor&&a->setBinary("Author",bytes.data(),static_cast<uint32>(bytes.size()))!=kResultOk)||
               (action==Action::PreviewLane&&(a->setInt("Lane",auditionLane)!=kResultOk||
                a->setInt("Generation",candidate.generation)!=kResultOk))){
                status_="Controller message refused";sync();return false;
            }
            pending_=candidate;pendingAction_=action;pendingHistory_=history;pendingRequest_=request;waiting_=true;
            const auto sent=sendMessage(msg);
            // A synchronous response may already have committed or rejected the edit.
            if(sent==kResultOk||!waiting_){sync();return sent==kResultOk;}
            waiting_=false;pendingRequest_=0;pendingHistory_=HistoryStep::None;
        }
        status_="Controller transport unavailable";sync();return false;
    }
    bool send(Action action,std::string_view command) {
        if(waiting_){status_="Previous edit awaiting processor receipt";sync();return false;}
        auto candidate=current_;
        if(action!=Action::Cancel) {
            if(command.empty()) {
                if(candidate.generation==std::numeric_limits<std::uint32_t>::max()){status_="Generation exhausted";sync();return false;}
                ++candidate.generation;
            } else if(!edit_command(candidate,command,status_)){sync();return false;}
        }
        return submit(action,candidate,action!=Action::Cancel&&!command.empty()?HistoryStep::Record:HistoryStep::None);
    }
    void preview_lane(unsigned lane) {
        if constexpr(poly) {
            if(lane>=current_.count){status_="Invalid lane";sync();return;}
            (void)submit(Action::PreviewLane,current_,HistoryStep::None,lane);
        }
    }
    void route_lane(unsigned lane) {
        if constexpr(poly) {
            if(waiting_||lane>=current_.count){status_="Lane route unavailable";sync();return;}
            const double value=current_.count>1?double(lane)/double(current_.count-1):0.;
            const auto id=firstID+1;
            if(beginEdit(id)!=kResultOk){status_="Host does not accept routing automation";sync();return;}
            const auto previous=getParamNormalized(id);
            const auto local=setParamNormalized(id,value);
            const auto sent=local==kResultOk?performEdit(id,value):kResultFalse;
            const auto ended=endEdit(id);
            if(sent==kResultOk&&ended==kResultOk)status_="Requested MIDI ch 1 -> lane "+std::to_string(lane+1);
            else {if(sent!=kResultOk)setParamNormalized(id,previous);status_="Host routing automation not confirmed";}
            sync();
        }
    }
    void history_step(HistoryStep step) {
        if(waiting_){status_="Previous edit awaiting processor receipt";sync();return;}
        auto candidate=current_;
        if(!history_.prepare(step,current_,candidate)){status_="No available history step";sync();return;}
        (void)submit(Action::Apply,candidate,step);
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
        current_=std::move(s.author);++viewRevision_;waiting_=false;pendingRequest_=0;pendingHistory_=HistoryStep::None;history_.clear();
        for(unsigned i=0;i<paramCount;++i)setParamNormalized(firstID+i,s.params[i]);
        status_="Restored authored generation "+std::to_string(current_.generation);sync();return kResultOk;
    }
    tresult PLUGIN_API notify(IMessage* msg) override {
        if(!msg||!msg->getMessageID())return kInvalidArgument;
        if(std::strcmp(msg->getMessageID(),receiptID)!=0)return EditControllerEx1::notify(msg);
        int64 status=-1,gen=0,old=0,request=0;auto* a=msg->getAttributes();
        if(!a||a->getInt("Status",status)!=kResultOk||a->getInt("Generation",gen)!=kResultOk||
           a->getInt("Request",request)!=kResultOk)return kResultFalse;
        (void)a->getInt("SupersededEpoch",old);
        // Delayed/stale receipts cannot consume a new transaction or its history.
        if(!waiting_||request!=pendingRequest_)return kResultOk;
        if((status==0||status==2)&&pendingAction_!=Action::Cancel&&gen==pending_.generation) {
            history_.accept(pendingHistory_,current_);
            if(pendingAction_==Action::PreviewLane)status_="Selected lane audition accepted";
            else {current_=pending_;++viewRevision_;status_="Accepted generation "+std::to_string(gen);}
            if(status==2)status_+="; superseded pending epoch "+std::to_string(old);
        } else if(status==3&&pendingAction_==Action::Cancel&&gen==current_.generation)status_="Cancellation accepted";
        else status_="Processor rejected edit";
        waiting_=false;pendingRequest_=0;pendingHistory_=HistoryStep::None;sync();return kResultOk;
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
// Native VSTGUI surface. Geometry is expressed in the view's parent coordinates;
// all transactions go through the existing controller/processor receipt path.
class WorkshopTimeline final:public VSTGUI::CView {
    using Item=TimelineItem;
    using Point=VSTGUI::CPoint;
    using Rect=VSTGUI::CRect;
    bool poly_;
    std::vector<Item> items_;
    TimelineWindow window_{};
    std::uint64_t generation_=0,dragGeneration_=0;
    unsigned row_=capacity,index_=0;
    bool dragging_=false,resizing_=false;
    Item dragItem_{};
    double startX_=0,currentX_=0;
    std::function<void(const Item&)> select_;
    std::function<void(const Item&,bool,double,double,std::uint64_t)> commit_;
    double width() const {return getViewSize().getWidth();}
    Rect itemRect(const Item& i) const {
        const auto r=getViewSize();
        const double x0=r.left+window_.x(i.begin,width()),x1=r.left+window_.x(i.end,width());
        return {x0,r.top+31.*i.row+3,std::max(x0+5.,x1),r.top+31.*i.row+27};
    }
    bool visible(const Item& i) const {
        return i.end>=window_.origin&&i.begin<=window_.origin+window_.span;
    }
    static VSTGUI::CColor colour(unsigned n) {
        constexpr std::array<std::array<unsigned char,3>,8> palette{{
            {{54,122,170}},{{44,143,119}},{{141,100,172}},{{183,116,64}},
            {{64,134,144}},{{158,86,116}},{{108,130,72}},{{100,109,173}}
        }};
        const auto p=palette[n%palette.size()];return {p[0],p[1],p[2],255};
    }
public:
    WorkshopTimeline(bool poly,std::function<void(const Item&)> select,
                     std::function<void(const Item&,bool,double,double,std::uint64_t)> commit)
        :CView(Rect(0,0,912,245)),poly_(poly),select_(std::move(select)),commit_(std::move(commit)) {
        setMouseEnabled(true);setTransparency(false);
    }
    void update(std::vector<Item> items,const TimelineWindow& window,unsigned row,unsigned index,std::uint64_t generation) {
        if(generation!=generation_)dragging_=false;
        items_=std::move(items);window_=window;row_=row;index_=index;generation_=generation;invalid();
    }
    void draw(VSTGUI::CDrawContext* ctx) override {
        using namespace VSTGUI;
        const auto r=getViewSize();const double left=r.left+TimelineWindow::gutter;
        ctx->saveGlobalState();
        ctx->setFillColor(CColor(18,24,32,255));ctx->drawRect(r,kDrawFilled);
        ctx->setFont(kNormalFontSmall);ctx->setFontColor(CColor(224,232,239,255));
        for(unsigned row=0;row<8;++row) {
            const double y=r.top+31.*row;
            ctx->setFillColor(row%2?CColor(29,39,49,255):CColor(36,47,60,255));
            ctx->drawRect(Rect(r.left,y,r.right,std::min(r.bottom,y+29)),kDrawFilled);
            std::string label=poly_?"Lane "+std::to_string(row+1):"";
            if(!poly_)for(const auto& item:items_)if(item.row==row) {
                label="#"+std::to_string(item.id)+" R"+std::to_string(item.role+1);break;
            }
            if(row==row_)label="> "+label;
            ctx->drawString(label.c_str(),Rect(r.left+3,y,left-2,y+28),kLeftText);
        }
        // Clip all scrolling time-domain graphics away from fixed lane labels.
        Rect old;ctx->getClipRect(old);
        Rect domain(left,r.top,r.right,r.bottom);domain.bound(old);ctx->setClipRect(domain);
        const double tick=window_.span<=4000?500.:window_.span/8.;
        const auto firstTick=std::ceil(window_.origin/tick)*tick;
        ctx->setFrameColor(CColor(70,85,100,255));ctx->setLineWidth(1.);
        for(double t=firstTick;t<=window_.origin+window_.span;t+=tick) {
            const double x=r.left+window_.x(t,width());
            ctx->drawLine(Point(x,r.top),Point(x,r.bottom));
        }
        for(const auto& item:items_)if(visible(item)) {
            auto b=itemRect(item);
            const bool selected=item.row==row_&&item.index==index_;
            auto c=colour(item.role);
            if(!poly_&&item.decision==Decision::Rejected)c=CColor(145,70,72,255);
            if(!poly_&&item.decision==Decision::Unresolved)c=CColor(145,119,62,255);
            if(!poly_&&item.decision==Decision::Supersedes)c=CColor(131,87,166,255);
            ctx->setFillColor(c);ctx->drawRect(b,kDrawFilled);
            ctx->setFrameColor(selected?CColor(255,234,143,255):CColor(22,29,37,255));
            ctx->setLineWidth(selected?2.:1.);ctx->drawRect(b,kDrawStroked);
            ctx->setFontColor(CColor(247,247,245,255));
            if(b.getWidth()>=16)ctx->drawString(item.label.c_str(),b,poly_?kCenterText:kLeftText);
            else if(!poly_)ctx->drawString(item.label.c_str(),Rect(b.right+3,b.top,b.right+275,b.bottom),kLeftText);
            if(poly_&&b.getWidth()>=10) {
                // A short line within each block displays authored pitch and stress.
                const double y=b.top+5.+(2400.-item.pitch)/4800.*14.;
                ctx->setFrameColor(CColor(237,210,134,255));ctx->setLineWidth(item.stress>0?2.:1.);
                ctx->drawLine(Point(b.left+2,y),Point(b.right-2,y));
                if(item.loopEnd){ctx->setFrameColor(CColor(255,220,96,255));ctx->drawLine(Point(b.right-1,b.top),Point(b.right-1,b.bottom));}
            }
        }
        if(dragging_) {
            ctx->setFrameColor(CColor(255,233,138,255));ctx->setLineWidth(2.);
            ctx->drawLine(Point(currentX_,r.top+31.*dragItem_.row),Point(currentX_,r.top+31.*dragItem_.row+29));
        }
        ctx->setClipRect(old);ctx->restoreGlobalState();setDirty(false);
    }
    VSTGUI::CMouseEventResult onMouseDown(Point& where,const VSTGUI::CButtonState& buttons) override {
        using namespace VSTGUI;
        if(!buttons.isLeftButton()||where.x<getViewSize().left+TimelineWindow::gutter)return kMouseEventNotHandled;
        for(auto it=items_.rbegin();it!=items_.rend();++it) {
            if(!visible(*it))continue;
            const auto b=itemRect(*it);
            if(!b.pointInside(where))continue;
            dragItem_=*it;dragGeneration_=generation_;startX_=currentX_=where.x;
            resizing_=poly_&&b.getWidth()>=8&&b.right<=getViewSize().right&&where.x>=b.right-5;
            dragging_=true;
            select_(dragItem_);invalid();return kMouseEventHandled;
        }
        return kMouseDownEventHandledButDontNeedMovedOrUpEvents;
    }
    VSTGUI::CMouseEventResult onMouseMoved(Point& where,const VSTGUI::CButtonState&) override {
        if(!dragging_)return VSTGUI::kMouseEventNotHandled;
        currentX_=where.x;invalid();return VSTGUI::kMouseEventHandled;
    }
    VSTGUI::CMouseEventResult onMouseUp(Point& where,const VSTGUI::CButtonState&) override {
        if(!dragging_)return VSTGUI::kMouseEventNotHandled;
        const auto dx=where.x-startX_;const auto item=dragItem_;const auto gen=dragGeneration_;
        dragging_=false;invalid();
        if(std::abs(dx)>=3.&&generation_==gen)commit_(item,resizing_,dx,width(),gen);
        return VSTGUI::kMouseEventHandled;
    }
    VSTGUI::CMouseEventResult onMouseCancel() override {
        dragging_=false;invalid();return VSTGUI::kMouseEventHandled;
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
    VSTGUI::CTextLabel* viewportLabel_=nullptr;
    WorkshopTimeline* timeline_=nullptr;
    TimelineWindow window_{};
    double timelineEnd_=0;
    std::vector<TimelineItem> timelineItems_;
    std::array<VSTGUI::CTextEdit*,32> fields_{};
    std::uint64_t fieldsGeneration_=0;
    std::uint32_t fieldsEvent_=0;
    unsigned fieldsLane_=capacity,role_=0,rule_=0,fieldsRole_=roleCapacity,fieldsRule_=7;
    std::string field(unsigned i) const {
        if(i>=fields_.size()||!fields_[i])return {};
        const char* p=fields_[i]->getText().data();return p?p:"";
    }
    void put(unsigned i,const std::string& value) {
        if(i<fields_.size()&&fields_[i])fields_[i]->setText(VSTGUI::UTF8String(value.c_str()));
    }
    template<class N> void number(unsigned i,N n) {
        std::ostringstream out;out.imbue(std::locale::classic());out<<std::setprecision(17)<<n;put(i,out.str());
    }
    std::string join(unsigned first,unsigned last) const {
        std::string value;
        for(unsigned i=first;i<=last;++i)value+=" "+field(i);
        return value;
    }
    bool safe_text(const std::string& s) const {return s.find('|')==std::string::npos;}
    void phrase_command(const std::string& prefix,unsigned text,unsigned phones) {
        const auto t=field(text),p=field(phones);
        if(!safe_text(t)||!safe_text(p)){owner_->status_="Text/phones cannot contain a pipe";sync();return;}
        workshop_command(prefix+" | "+t+(p.empty()?"":" | "+p));
    }
    void timeline_select(const TimelineItem& item) {
        if constexpr(poly){lane_=item.row;phone_=item.index;phonePage_=phone_/8;}
        else {eventID_=item.id;if(item.role<owner_->current_.roleCount)role_=item.role;}
        sync();
    }
    void timeline_commit(const TimelineItem& item,bool resize,double dx,double width,std::uint64_t generation) {
        if(owner_->viewRevision_!=generation||owner_->waiting_)return;
        if constexpr(poly) {
            if(resize) {
                const auto change=timeline_resize_delta(window_,item,dx,width);
                if(change)workshop_command("slice "+std::to_string(item.row)+" "+std::to_string(item.index)+" 1 duration "+std::to_string(change));
            } else {
                const auto target=timeline_move_target(timelineItems_,item,(item.begin+item.end)*.5+window_.delta(dx,width));
                if(target!=item.index) {
                    workshop_command("move "+std::to_string(item.row)+" "+std::to_string(item.index)+" "+std::to_string(target));
                }
            }
        } else {
            const auto ms=timeline_event_time(window_,item,dx,width);
            if(ms!=item.begin)workshop_command("retime "+std::to_string(item.id)+" "+std::to_string(ms));
        }
    }
    void refresh_fields() {
        const auto& s=owner_->current_;
        const bool changed=fieldsGeneration_!=owner_->viewRevision_;
        if constexpr(poly) {
            if(lane_>=s.count)return;
            if(changed||fieldsLane_!=lane_) {
                const auto& l=s.lanes[lane_];
                put(0,std::string(l.phrase.text.data()));put(1,"");
                number(2,l.patch.pitch);number(3,l.patch.pan);number(4,l.patch.gain);
                number(5,l.patch.character);number(6,l.patch.rate);number(7,l.delayMs);
                number(8,l.phrase.mode==mhac::tts::PhrasePlaybackMode::Loop?1:0);
                number(9,static_cast<unsigned>(l.patch.excitation));
                fieldsLane_=lane_;
            }
        } else {
            const auto index=selected_event();
            if(changed||fieldsEvent_!=eventID_) {
                if(index<s.count) {
                    const auto& e=s.events[index];number(2,e.source);number(3,e.atMs);
                    number(4,static_cast<unsigned>(e.intent));number(5,static_cast<unsigned>(e.knowledge));number(6,e.target);
                    put(0,e.overridePhrase?std::string(e.phrase.text.data()):"");put(1,"");
                } else {for(unsigned i=2;i<=6;++i)number(i,0);put(0,"");put(1,"");}
                fieldsEvent_=eventID_;
            }
            if(role_>=s.roleCount)role_=0;
            if(changed||fieldsRole_!=role_) {
                const auto& r=s.roles[role_];number(10,role_);number(11,unsigned(r.note));number(12,r.patch.pitch);
                number(13,r.patch.pan);number(14,r.patch.gain);number(15,r.patch.character);
                number(16,r.patch.rate);number(17,static_cast<unsigned>(r.style));fieldsRole_=role_;
            }
            if(changed||fieldsRule_!=rule_) {
                const auto& p=rule_<3?s.rules.statement[rule_]:s.rules.relation[rule_-3];
                number(20,rule_);put(21,std::string(p.text.data()));put(22,"");fieldsRule_=rule_;
            }
        }
        fieldsGeneration_=owner_->viewRevision_;
    }
    bool field_index(unsigned i,unsigned max,unsigned& dest) {
        std::istringstream in(field(i));unsigned n=0;
        if(!(in>>n)||!done(in)||n>=max){owner_->status_="Invalid selection index";sync();return false;}
        dest=n;return true;
    }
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
        if(tag==9400||tag==9401){owner_->history_step(tag==9400?HistoryStep::Undo:HistoryStep::Redo);return;}
        if(tag==9402||tag==9403){window_.zoom(tag==9402,timelineEnd_);sync();return;}
        if(tag==9404||tag==9405){window_.pan(tag==9405,timelineEnd_);sync();return;}
        if(tag==9406){window_.cycle_snap();sync();return;}
        if(tag==9407){window_.origin=0;sync();return;}
        if constexpr(poly) {
            if(tag==9410){phrase_command("lanephrase "+std::to_string(lane_),0,1);return;}
            if(tag==9411){workshop_command("lanepatch "+std::to_string(lane_)+join(2,9));return;}
            if(tag==9421){owner_->preview_lane(lane_);return;}
            if(tag==9422){owner_->route_lane(lane_);return;}
        } else {
            if(tag==9410){phrase_command("eventphrase "+std::to_string(eventID_),0,1);return;}
            if(tag==9411){workshop_command("eventmeta "+std::to_string(eventID_)+join(2,6));return;}
            if(tag==9412){workshop_command("eventnew"+join(2,6));return;}
            if(tag==9413){workshop_command("clearphrase "+std::to_string(eventID_));return;}
            if(tag==9414){if(field_index(10,owner_->current_.roleCount,role_)){fieldsRole_=roleCapacity;sync();}return;}
            if(tag==9415){workshop_command("rolepatch "+std::to_string(role_)+join(11,17));return;}
            if(tag==9416){workshop_command("addrole");return;}
            if(tag==9417){if(field_index(20,7,rule_)){fieldsRule_=7;sync();}return;}
            if(tag==9418){phrase_command("rule "+std::to_string(rule_),21,22);return;}
        }
        if(tag==9013||tag==9014) {
            if constexpr(!poly) {
                const auto& s=owner_->current_;
                const auto old=page_;
                if(tag==9013&&page_)--page_;
                if(tag==9014&&(page_+1)*8<s.count)++page_;
                if(page_!=old&&page_*8<s.count)window_.origin=s.events[page_*8].atMs;
            }
            sync();return;
        }
        if(tag>=9300&&tag<9308) {
            const unsigned row=static_cast<unsigned>(tag-9300);
            if constexpr(poly) {
                if(row<owner_->current_.count){lane_=row;phone_=0;phonePage_=0;}
            } else {
                const unsigned index=row+page_*8;
                if(index<owner_->current_.count) {
                    eventID_=owner_->current_.events[index].id;
                    if(owner_->current_.events[index].source<owner_->current_.roleCount)role_=owner_->current_.events[index].source;
                }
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
    VSTGUI::CView* createView(const VSTGUI::UIAttributes& attributes,const VSTGUI::IUIDescription*) override {
        const auto* name=attributes.getAttributeValue("custom-view-name");
        if(name&&*name=="WorkshopTimeline") {
            timeline_=new WorkshopTimeline(poly,[this](const TimelineItem& item){timeline_select(item);},
                [this](const TimelineItem& item,bool resize,double dx,double width,std::uint64_t gen){timeline_commit(item,resize,dx,width,gen);});
            return timeline_;
        }
        return nullptr;
    }
    VSTGUI::CView* verifyView(VSTGUI::CView* view,const VSTGUI::UIAttributes&,const VSTGUI::IUIDescription*) override {
        if(auto* e=dynamic_cast<VSTGUI::CTextEdit*>(view)) {
            if(e->getTag()==9001)command_=e;
            if(e->getTag()>=9500&&e->getTag()<9532) {
                fields_[static_cast<unsigned>(e->getTag()-9500)]=e;fieldsGeneration_=0;
            }
        }
        if(auto* b=dynamic_cast<VSTGUI::CTextButton*>(view)) {
            const auto tag=b->getTag();
            if(tag>=9300&&tag<9308)selectRows_[static_cast<unsigned>(tag-9300)]=b;
            if(tag>=9320&&tag<9328)phoneBlocks_[static_cast<unsigned>(tag-9320)]=b;
        }
        if(auto* l=dynamic_cast<VSTGUI::CTextLabel*>(view)) {
            const auto tag=l->getTag();
            if(tag==9090)status_=l;
            if(tag==9390)selection_=l;
            if(tag==9420)viewportLabel_=l;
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
        if constexpr(poly) {
            if(lane_>=s.count){lane_=0;phone_=0;phonePage_=0;}
            if(lane_<s.count&&phone_>=s.lanes[lane_].phrase.count){phone_=0;phonePage_=0;}
        } else if(page_*8>=s.count&&page_>0)page_=s.count?(s.count-1)/8:0;
        refresh_fields();
        if constexpr(poly)timelineItems_=timeline_items(s);
        else timelineItems_=timeline_items(s,compiled.get(),page_);
        timelineEnd_=timeline_end(timelineItems_);
        window_.fit(timelineEnd_);
        if(timeline_) {
            const auto e=selected_event();
            timeline_->update(timelineItems_,window_,poly?lane_:(e<eventCapacity&&e/8==page_?e%8:capacity),
                poly?phone_:e,owner_->viewRevision_);
        }
        if(viewportLabel_) {
            const auto view=std::to_string(static_cast<unsigned>(window_.origin))+".."+
                std::to_string(static_cast<unsigned>(window_.origin+window_.span))+" ms | snap "+
                (window_.snap?std::to_string(window_.snap)+" ms":"off")+" | 120 BPM ref";
            viewportLabel_->setText(VSTGUI::UTF8String(view.c_str()));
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
