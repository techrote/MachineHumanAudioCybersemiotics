#include "plugin_state.hpp"
#include "workshop_timeline.hpp"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/plugprovider.h"
#include "public.sdk/source/common/memorystream.h"
#include "pluginterfaces/base/funknownimpl.h"
#include "pluginterfaces/gui/iplugview.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/vstspeaker.h"
#include <array>
#include <cstdint>
#include <cstring>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

using namespace Steinberg;
using namespace Steinberg::Vst;

namespace {

void require(bool ok,const char* where){if(!ok)throw std::runtime_error(where);}
void ok(tresult r,const char* where){if(r!=kResultOk&&r!=kResultTrue)throw std::runtime_error(std::string(where)+" result="+std::to_string(r));}

std::vector<std::uint8_t> save(IComponent* c){
    MemoryStream s;
    ok(c->getState(&s),"editor getState");
    require(s.getSize()>0&&s.getSize()<65536,"editor state size");
    const auto* p=reinterpret_cast<const std::uint8_t*>(s.getData());
    return {p,p+s.getSize()};
}
void restore_controller(IEditController* controller,const std::vector<std::uint8_t>& state){
    MemoryStream s(const_cast<std::uint8_t*>(state.data()),TSize(state.size()));
    ok(controller->setComponentState(&s),"editor setComponentState");
}
std::uint32_t le32(const std::vector<std::uint8_t>& b,std::size_t o){
    require(o+4<=b.size(),"le32 bounds");
    return std::uint32_t(b[o])|(std::uint32_t(b[o+1])<<8)|(std::uint32_t(b[o+2])<<16)|(std::uint32_t(b[o+3])<<24);
}

class Handler final : public U::Implements<U::Directly<IComponentHandler>> {
public:
    std::uint32_t beginCount=0,performCount=0,endCount=0,restartCount=0;
    tresult PLUGIN_API beginEdit(ParamID) override {++beginCount;return kResultOk;}
    tresult PLUGIN_API performEdit(ParamID,ParamValue value) override {
        require(std::isfinite(value)&&value>=0.0&&value<=1.0,"editor performEdit value");
        ++performCount;
        return kResultOk;
    }
    tresult PLUGIN_API endEdit(ParamID) override {++endCount;return kResultOk;}
    tresult PLUGIN_API restartComponent(int32) override {++restartCount;return kResultOk;}
};

class Frame final : public U::Implements<U::Directly<IPlugFrame>> {
public:
    tresult PLUGIN_API resizeView(IPlugView* view,ViewRect* size) override {
        if(!view||!size)return kInvalidArgument;
        return view->onSize(size);
    }
};

void consume_commands(IAudioProcessor* proc){
    ProcessData d{};
    d.processMode=kRealtime;
    d.symbolicSampleSize=kSample32;
    d.numSamples=0;
    ok(proc->process(d),"consume editor command");
}

#ifdef _WIN32
void pump(){
    MSG msg{};
    while(PeekMessageW(&msg,nullptr,0,0,PM_REMOVE)){
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }
}
void click(HWND parent,int x,int y){
    HWND target=GetWindow(parent,GW_CHILD);
    if(!target)target=parent;
    const LPARAM p=MAKELPARAM(x,y);
    SendMessageW(target,WM_MOUSEMOVE,0,p);
    SendMessageW(target,WM_LBUTTONDOWN,MK_LBUTTON,p);
    SendMessageW(target,WM_LBUTTONUP,0,p);
    pump();
}
void drag(HWND parent,int x0,int y0,int x1,int y1){
    HWND target=GetWindow(parent,GW_CHILD);
    if(!target)target=parent;
    SendMessageW(target,WM_MOUSEMOVE,0,MAKELPARAM(x0,y0));
    SendMessageW(target,WM_LBUTTONDOWN,MK_LBUTTON,MAKELPARAM(x0,y0));
    SendMessageW(target,WM_MOUSEMOVE,MK_LBUTTON,MAKELPARAM(x1,y1));
    SendMessageW(target,WM_LBUTTONUP,0,MAKELPARAM(x1,y1));
    pump();
}
#endif

void exercise_editor(const char* path,ParamID first){
    auto host=owned(new HostApplication);
    PluginContextFactory::instance().setPluginContext(host.get());
    std::string err;
    auto module=VST3::Hosting::Module::create(path,err);
    if(!module)throw std::runtime_error(err);
    auto factory=module->getFactory();
    factory.setHostContext(host.get());
    bool found=false;
    for(const auto& info:factory.classInfos()){
        if(info.category()!=kVstAudioEffectClass)continue;
        found=true;
        auto provider=owned(new PlugProvider(factory,info,true));
        require(provider->initialize(),"PlugProvider initialize");
        auto component=provider->getComponentPtr();
        auto controller=provider->getControllerPtr();
        require(component&&controller,"component/controller pair");
        FUnknownPtr<IAudioProcessor> proc(component);
        require(proc.getInterface()!=nullptr,"editor processor interface");

        auto handler=owned(new Handler);
        ok(controller->setComponentHandler(handler.get()),"setComponentHandler");

        const auto baseline=save(component);
        restore_controller(controller,baseline);

        SpeakerArrangement out=SpeakerArr::kStereo;
        ok(proc->setBusArrangements(nullptr,0,&out,1),"editor arrangement");
        ProcessSetup setup{kRealtime,kSample32,64,48000.0};
        ok(proc->setupProcessing(setup),"editor setupProcessing");
        ok(component->activateBus(kAudio,kOutput,0,true),"editor activate audio");
        ok(component->activateBus(kEvent,kInput,0,true),"editor activate events");
        ok(component->setActive(true),"editor active");
        ok(proc->setProcessing(true),"editor processing");

        auto view=owned(controller->createView(ViewType::kEditor));
        require(bool(view),"actual editor create");
        ViewRect size{};
        ok(view->getSize(&size),"actual editor getSize");
        require(size.getWidth()>=600&&size.getHeight()>=300,"editor dimensions");
        auto frame=owned(new Frame);
        ok(view->setFrame(frame.get()),"actual editor setFrame");

#ifdef _WIN32
        require(view->isPlatformTypeSupported(kPlatformTypeHWND)==kResultTrue,"editor HWND support");
        HWND hwnd=CreateWindowExW(0,L"STATIC",L"MHAC TTS Editor Qualification",WS_OVERLAPPED,
                                  0,0,size.getWidth(),size.getHeight(),nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
        require(hwnd!=nullptr,"create hidden editor parent");
        ok(view->attached(hwnd,kPlatformTypeHWND),"actual editor attach");
        pump();

        require(first==2300||first==2400,"new instrument identity");
        ok(proc->setProcessing(false),"stop before authoring");
        click(hwnd,95,129);
        const auto staged=save(component);
        require(staged.size()>44&&staged[0]=='F'&&staged[1]=='V'&&staged[2]=='0'&&staged[3]=='1',"FV01 state");
        require(le32(staged,44)>=2&&staged!=baseline,"editor stopped-save new authored generation");
        // Actual workshop VSTGUI interactions, stopped host. Decode exact state
        // rather than accepting a generation increment as a feature witness.
        namespace f=mhac::tts::foundry3;
        click(hwnd,142,709); // named workshop preset 4
        const auto selected=save(component);
        require(selected!=staged,"named workshop preset button did not apply");
        if(first==2300) {
            f::PluginState<f::PolyTraits> before{},after{},moved{};
            require(f::decode_plugin(selected,before),"poly workshop preset decode");
            const auto expected=f::workshop_poly(0);
            require(before.author.lanes[0].phrase.text==expected.lanes[0].phrase.text,"Paper Canon preset identity");
            click(hwnd,61,294); // lane 1
            click(hwnd,80,575); // phone 1
            click(hwnd,317,645); // +20ms
            require(f::decode_plugin(save(component),after),"poly resized state decode");
            require(after.author.lanes[0].phrase.performance[0].durationMs==
                    before.author.lanes[0].phrase.performance[0].durationMs+20,
                    "workshop resize changes exact duration");
            click(hwnd,717,645); // move right
            require(f::decode_plugin(save(component),moved),"poly moved state decode");
            require(moved.author.lanes[0].phrase.phones[1]==after.author.lanes[0].phrase.phones[0]&&
                    moved.author.lanes[0].phrase.performance[1].durationMs==after.author.lanes[0].phrase.performance[0].durationMs,
                    "workshop phone move preserves tuple");
        } else {
            f::PluginState<f::SemanticTraits> before{},after{},styled{};
            require(f::decode_plugin(selected,before),"semantic workshop preset decode");
            const auto expected=f::workshop_semantic(0);
            require(before.author.events[0].phrase.text==expected.events[0].phrase.text,"Two Lanterns preset identity");
            click(hwnd,61,294); // event 1
            click(hwnd,317,611); // later 100ms
            require(f::decode_plugin(save(component),after),"retimed scenario decode");
            require(after.author.events[0].id==before.author.events[0].id&&
                    after.author.events[0].atMs==before.author.events[0].atMs+100&&
                    mhac::tts::encode_phrase_wire(after.author.events[0].phrase)==mhac::tts::encode_phrase_wire(before.author.events[0].phrase),
                    "workshop retime preserves exact authored phrase");
            click(hwnd,517,611); // cycle role style
            require(f::decode_plugin(save(component),styled),"styled scenario decode");
            require(styled.author.roles[0].style!=after.author.roles[0].style,"workshop role style changed");
        }
        // Native HWND gesture witnesses for proportional time-domain editing.
        // Coordinates share the actual resource's fixed 912px timeline and
        // native model, but the component state is the authoritative result.
        const f::TimelineWindow window{};
        constexpr double timelineWidth=912.;
        constexpr int timelineX=20+88,timelineY=50+230;
        if(first==2300) {
            f::PluginState<f::PolyTraits> before{},after{},undone{},redone{};
            require(f::decode_plugin(save(component),before),"M2 original poly state");
            const auto items=f::timeline_items(before.author);
            const f::TimelineItem* item=nullptr;
            for(const auto& candidate:items)if(candidate.row==0&&
                window.x(candidate.end,timelineWidth)-window.x(candidate.begin,timelineWidth)>=9.&&
                candidate.end<window.span-300.){
                item=&candidate;break;
            }
            require(item!=nullptr,"M2 visible resizable phonetic block");
            const int x=timelineX+static_cast<int>(std::floor(window.x(item->end,timelineWidth)))-2;
            const int y=timelineY+14;
            const auto delta=f::timeline_resize_delta(window,*item,40.,timelineWidth);
            drag(hwnd,x,y,x+40,y);
            require(f::decode_plugin(save(component),after),"M2 resized poly state");
            require(after.author.lanes[0].phrase.performance[item->index].durationMs==
                    before.author.lanes[0].phrase.performance[item->index].durationMs+delta,
                    "actual phonetic edge drag changes duration");
            click(hwnd,478,129); // undo
            require(f::decode_plugin(save(component),undone),"M2 undo decode");
            require(undone.author.generation>after.author.generation,"undo is a new transaction");
            undone.author.generation=before.author.generation;
            require(f::encode_score(undone.author)==f::encode_score(before.author),"undo exact phonetic document");
            click(hwnd,558,129); // redo
            require(f::decode_plugin(save(component),redone),"M2 redo decode");
            require(redone.author.generation>after.author.generation,"redo is a new transaction");
            redone.author.generation=after.author.generation;
            require(f::encode_score(redone.author)==f::encode_score(after.author),"redo exact phonetic document");
            // Drag a sufficiently wide body to a different unit, then check
            // both phone and performance moved. Keep it away from resize edge.
            const auto changed=f::timeline_items(after.author);
            const f::TimelineItem* src=nullptr;const f::TimelineItem* dest=nullptr;
            for(const auto& candidate:changed)if(candidate.row==0&&candidate.end<window.span&&
                window.x(candidate.end,timelineWidth)-window.x(candidate.begin,timelineWidth)>=13.){
                if(!src)src=&candidate;else if(candidate.index!=src->index){dest=&candidate;break;}
            }
            require(src&&dest,"M2 visible move witnesses");
            const int from=timelineX+static_cast<int>(std::lround(window.x((src->begin+src->end)*.5,timelineWidth)));
            const int to=timelineX+static_cast<int>(std::lround(window.x((dest->begin+dest->end)*.5,timelineWidth)));
            drag(hwnd,from,y,to,y);
            f::PluginState<f::PolyTraits> moved{};
            require(f::decode_plugin(save(component),moved),"M2 dragged move decode");
            const auto expected=after.author.lanes[0].phrase.performance[src->index];
            const auto actual=moved.author.lanes[0].phrase.performance[dest->index];
            require(moved.author.lanes[0].phrase.phones[dest->index]==after.author.lanes[0].phrase.phones[src->index]&&
                    actual.durationMs==expected.durationMs&&actual.stress==expected.stress&&actual.pitchCents==expected.pitchCents&&
                    moved.author.generation>after.author.generation,"actual body drag reorders full phone tuple");
            // The dedicated phrase form must recompile the selected lane,
            // retaining its patch; use the existing displayed source.
            click(hwnd,890,180);
            f::PluginState<f::PolyTraits> rebuilt{};
            require(f::decode_plugin(save(component),rebuilt)&&rebuilt.author.generation>moved.author.generation,
                    "actual phrase form commits");
            const auto fresh=mhac::tts::make_phrase_document(rebuilt.author.lanes[0].phrase.text.data());
            require(rebuilt.author.lanes[0].phrase.count==fresh.count&&
                    rebuilt.author.lanes[0].phrase.performance[0].durationMs==fresh.performance[0].durationMs,
                    "phrase form recompiled actual source");
        } else {
            f::PluginState<f::SemanticTraits> before{},after{},undone{},redone{},added{},cleared{};
            require(f::decode_plugin(save(component),before),"M2 original context state");
            auto compiled=std::make_unique<f::Dialogue>();
            require(f::compile_dialogue(before.author,48000,*compiled),"M2 actual compiler");
            const auto events=f::timeline_items(before.author,compiled.get(),0);
            require(!events.empty()&&events.front().begin<window.span-500.,"M2 visible event");
            const auto item=events.front();
            const int x=timelineX+static_cast<int>(std::floor(window.x(item.begin,timelineWidth)))+2;
            const int y=timelineY+14;
            const auto time=f::timeline_event_time(window,item,40.,timelineWidth);
            drag(hwnd,x,y,x+40,y);
            require(f::decode_plugin(save(component),after),"M2 dragged context decode");
            require(after.author.events[0].id==before.author.events[0].id&&after.author.events[0].atMs==time&&
                    mhac::tts::encode_phrase_wire(after.author.events[0].phrase)==mhac::tts::encode_phrase_wire(before.author.events[0].phrase),
                    "actual event drag preserves identity and phrase");
            click(hwnd,478,129);
            require(f::decode_plugin(save(component),undone)&&undone.author.generation>after.author.generation,"M2 contextual undo");
            undone.author.generation=before.author.generation;
            require(f::encode_scenario(undone.author)==f::encode_scenario(before.author),"undo exact contextual document");
            click(hwnd,558,129);
            require(f::decode_plugin(save(component),redone)&&redone.author.generation>after.author.generation,"M2 contextual redo");
            redone.author.generation=after.author.generation;
            require(f::encode_scenario(redone.author)==f::encode_scenario(after.author),"redo exact contextual document");
            click(hwnd,935,180); // add using dedicated metadata fields
            require(f::decode_plugin(save(component),added)&&added.author.count==redone.author.count+1,"actual event form adds event");
            // Re-select original event, then use the rule instead of override.
            click(hwnd,61,294);click(hwnd,960,225);
            require(f::decode_plugin(save(component),cleared)&&!cleared.author.events[0].overridePhrase&&
                    cleared.author.events[0].id==before.author.events[0].id,
                    "actual event form clears override without changing ID");
        }
        // Viewport-only operations must not mutate the authored state.
        const auto noEdit=save(component);
        click(hwnd,638,129);click(hwnd,720,129);
        require(save(component)==noEdit,"zoom does not alter authored state");
        std::cout<<"WORKSHOP_M2_GUI_PASS "<<first<<" proportional drag, undo/redo, structured form, viewport\n";
        const auto workshop=save(component);
        restore_controller(controller,workshop);
        ok(proc->setProcessing(true),"resume after authored save");
        consume_commands(proc.getInterface());
        require(save(component)==workshop,"workshop stopped save/applied exact state");
        click(hwnd,240,129); // audition current authored state
        consume_commands(proc.getInterface());
        const auto auditioned=save(component);
        click(hwnd,370,129); // cancel
        consume_commands(proc.getInterface());
        require(save(component)==auditioned,"cancel preserves authored state");
        std::cout<<"WORKSHOP_GUI_PASS "<<first<<" selection, preset, exact edit, stopped-save, audition/cancel\n";
        ok(view->removed(),"actual editor removed");
        view->setFrame(nullptr);
        DestroyWindow(hwnd);
#else
        // Headless Linux still constructs the real VST3Editor, parses the UIDescription
        // and validates its declared dimensions. Native platform attachment is exercised
        // on Windows where a real hidden HWND is available.
#endif

        ok(proc->setProcessing(false),"editor stop");
        ok(component->setActive(false),"editor deactivate");
        controller->setComponentHandler(nullptr);
        std::cout<<"VST_TTS003_EDITOR_PASS name="<<info.name()
                 <<" width="<<size.getWidth()<<" height="<<size.getHeight()
                 <<" begin="<<handler->beginCount<<" perform="<<handler->performCount
                 <<" end="<<handler->endCount<<"\n";
        break;
    }
    require(found,"no audio component for editor");
    PluginContextFactory::instance().setPluginContext(nullptr);
}

} // namespace

int main(int argc,char** argv){
    try{
        require(argc==3,"usage: mhac_tts_editor_probe bundle first-param-id");
        const ParamID first=ParamID(std::stoul(argv[2]));
        exercise_editor(argv[1],first);
        return 0;
    }catch(const std::exception& e){
        std::cerr<<"VST_TTS_EDITOR_FAIL "<<e.what()<<"\n";
        PluginContextFactory::instance().setPluginContext(nullptr);
        return 1;
    }
}
