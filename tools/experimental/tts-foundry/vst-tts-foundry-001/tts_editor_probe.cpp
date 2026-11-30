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

        if(first==2100){
            // LOGOS Compile + Apply button (absolute editor coordinates).
            ok(proc->setProcessing(false),"LOGOS stop before authored save");
            click(hwnd,160,160);
            const auto staged=save(component);
            require(staged.size()==876&&staged[0]=='L'&&staged[1]=='G'&&staged[2]=='0'&&staged[3]=='2',"LOGOS editor staged state schema");
            require(le32(staged,32)>=2,"LOGOS editor save-before-process generation");
            ok(proc->setProcessing(true),"LOGOS resume after authored save");
            consume_commands(proc.getInterface());
            const auto applied=save(component);
            require(applied==staged,"LOGOS staged/applied authored state mismatch");
        }else if(first==2200){
            // ARTICULUM Plan + Apply button.
            ok(proc->setProcessing(false),"ARTICULUM stop before authored save");
            click(hwnd,160,366);
            const auto staged=save(component);
            require(staged.size()==4744&&staged[0]=='A'&&staged[1]=='R'&&staged[2]=='0'&&staged[3]=='3',"ARTICULUM editor staged state schema");
            require(staged[32]==1,"ARTICULUM editor staged automatic mode");
            require(le32(staged,44)>=2,"ARTICULUM editor save-before-process generation");
            ok(proc->setProcessing(true),"ARTICULUM resume after authored save");
            consume_commands(proc.getInterface());
            const auto applied=save(component);
            require(applied==staged,"ARTICULUM staged/applied authored state mismatch");

            const auto editsBefore=handler->performCount;
            // Drag directly in the custom 24-section tract view.
            drag(hwnd,260,150,520,112);
            consume_commands(proc.getInterface());
            const auto manual=save(component);
            require(manual[32]==0,"ARTICULUM tract drag returns manual mode");
            require(handler->performCount>editsBefore,"ARTICULUM tract drag emits host edits");
        }else{
            throw std::runtime_error("unexpected first parameter id");
        }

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
        std::cout<<"VST_TTS_EDITOR_PASS name="<<info.name()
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
