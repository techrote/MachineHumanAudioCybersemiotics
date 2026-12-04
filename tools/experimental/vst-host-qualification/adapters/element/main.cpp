// SPDX-License-Identifier: GPL-3.0-or-later
// Opt-in qualification extension for pinned Element. This deliberately uses
// Element's plugin factory, model/engine binding, graph renderer and .els codec.
#include <element/context.hpp>
#include <element/plugins.hpp>
#include <element/session.hpp>
#include <element/settings.hpp>
#include <element/node.hpp>
#include "engine/graphmanager.hpp"
#include "engine/graphnode.hpp"
#include "engine/ionode.hpp"
#include "ui/nodeeditorfactory.hpp"
#include "pluginterfaces/vst/ivstcomponent.h"

#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <iostream>
#include <functional>
#include <stdexcept>
#include <vector>
#if JUCE_LINUX
#include "native_x11.hpp"
namespace mhac_native = mhac_x11;
#elif JUCE_WINDOWS
#include "native_win32.hpp"
namespace mhac_native = mhac_win32;
#endif

using namespace juce;
using namespace element;

namespace {
std::atomic<const void*> observedProcessor { nullptr };
std::atomic<uint64_t> observedProcessCalls { 0 }, observedProcessFrames { 0 };
std::atomic<uint64_t> observedInputMidiEvents { 0 };
}

// Called only after the pinned native Element graphbuilder processBlock returns.
// Bypassed processing and other graph processors cannot increment this witness.
extern "C" void mhac_element_processed (const void* processor, int frames, int inputMidiEvents)
{
    if (processor == observedProcessor.load (std::memory_order_relaxed))
    {
        observedProcessCalls.fetch_add (1, std::memory_order_relaxed);
        observedProcessFrames.fetch_add ((uint64_t) frames, std::memory_order_relaxed);
        observedInputMidiEvents.fetch_add ((uint64_t) inputMidiEvents, std::memory_order_relaxed);
    }
}

namespace {
var object() { return var (new DynamicObject()); }
var field (const var& v, const char* name) { return v.getProperty (name, var()); }
void put (var& v, const char* key, const var& value) { v.getDynamicObject()->setProperty (key, value); }
void require (bool ok, const String& why) { if (! ok) throw std::runtime_error (why.toStdString()); }
String text (const var& v, const char* key) { return field (v, key).toString(); }
var check (const char* status, const String& detail)
{
    auto v = object(); put (v, "status", status); put (v, "detail", detail); return v;
}
void pass (var& report, const char* name, const String& detail)
{
    auto checks = field (report, "checks"); put (checks, name, check ("PASS", detail));
}
Array<var> array (const var& v)
{
    return v.isArray() ? *v.getArray() : Array<var>();
}
String argument (int argc, char** argv, const String& name)
{
    for (int i = 1; i + 1 < argc; ++i) if (String (argv[i]) == name) return argv[i + 1];
    return {};
}
void pump (int milliseconds = 30)
{
    MessageManager::getInstance()->runDispatchLoopUntil (milliseconds);
}
String parameterId (AudioProcessorParameter* p)
{
    auto* hosted = dynamic_cast<HostedAudioProcessorParameter*> (p);
    require (hosted != nullptr, "Hosted parameter has no stable format parameter identity");
    return hosted->getParameterID();
}
AudioProcessorParameter* parameter (AudioPluginInstance& instance, const String& id)
{
    for (auto* p : instance.getParameters()) if (parameterId (p) == id) return p;
    throw std::runtime_error (("Parameter ID absent from loaded plugin: " + id).toStdString());
}
String componentId (AudioPluginInstance& instance)
{
    const auto* vst3 = instance.getVST3Client();
    require (vst3 != nullptr, "Loaded instance is not a VST3 client");
    // The preset is produced by JUCE's actual held component, using its CID.
    // VST3 preset header: magic[4], little-endian version[4], ASCII CID[32].
    const auto preset = vst3->getPreset();
    require (preset.getSize() >= 48, "Actual component did not provide a VST3 preset header");
    const auto* bytes = static_cast<const char*> (preset.getData());
    require (std::memcmp (bytes, "VST3", 4) == 0, "Invalid runtime VST3 preset magic");
    auto cid = String::fromUTF8 (bytes + 8, 32).toUpperCase();
    require (cid.length() == 32 && cid.containsOnly ("0123456789ABCDEF"), "Invalid runtime component CID");
    return cid;
}
String controllerId (AudioPluginInstance& instance)
{
    auto* vst3 = instance.getVST3Client();
    if (vst3 == nullptr || vst3->getIComponentPtr() == nullptr) return {};
    Steinberg::TUID id {};
    if (vst3->getIComponentPtr()->getControllerClassId (id) != Steinberg::kResultOk) return {};
    char out[33] {};
    Steinberg::FUID (id).toString (out);
    return String (out).toUpperCase();
}
var parameters (AudioPluginInstance& instance)
{
    Array<var> values;
    for (auto* p : instance.getParameters())
    {
        auto v = object(); put (v, "id", parameterId (p));
        put (v, "name", p->getName (256)); put (v, "value", p->getValue()); values.add (v);
    }
    return var (values);
}
void verifyParameters (AudioPluginInstance& instance, const var& spec, bool restore, var& report)
{
    const auto expected = array (field (field (spec, "plugin"), "parameters"));
    require (! expected.isEmpty(), "Case must declare actual expected parameter identities");
    require (instance.getParameters().size() == expected.size(), "Complete runtime parameter count differs from contract");
    for (int i = 0; i < expected.size(); ++i)
    {
        const auto& e = expected.getReference (i);
        auto* p = instance.getParameters().getUnchecked (i);
        require (parameterId (p) == text (e, "id"), "Runtime parameter ID/order differs from contract");
        require (p->getName (256) == text (e, "name"), "Parameter name disagrees with expected ID");
    }
    for (const auto& setting : array (field (spec, "parameters")))
    {
        auto* p = parameter (instance, text (setting, "id"));
        const double value = field (setting, "value");
        require (std::isfinite (value) && value >= 0 && value <= 1, "Invalid normalized parameter value");
        if (! restore)
        {
            p->beginChangeGesture(); p->setValueNotifyingHost ((float) value); p->endChangeGesture();
        }
        const double observed = p->getValue();
        if (! std::isfinite (observed) || std::abs (observed - value) >= 1.0e-5)
        {
            auto mismatch = object(); put (mismatch, "id", parameterId (p)); put (mismatch, "name", p->getName (256));
            put (mismatch, "expected", value); put (mismatch, "actual", observed); put (report, "parameter_mismatch", mismatch);
            auto actualPlugin = field (report, "plugin"); put (actualPlugin, "parameters", parameters (instance));
            const auto detail = "Configured/restored parameter value mismatch: " + parameterId (p) + " (" + p->getName (256)
                              + ") expected " + String (value, 9) + " actual " + String (observed, 9);
            auto checks = field (report, "checks"); put (checks, "parameters", check ("FAIL", detail));
            require (false, detail);
        }
    }
}
var topology (GraphNode& graph)
{
    auto result = object(); Array<var> nodes, arcs;
    for (int i = 0; i < graph.getNumNodes(); ++i)
    {
        auto* node = graph.getNode (i); auto n = object();
        put (n, "id", (int64) node->nodeId); put (n, "name", node->getName());
        put (n, "audio_inputs", node->getNumAudioInputs()); put (n, "audio_outputs", node->getNumAudioOutputs());
        put (n, "midi_inputs", node->getNumPorts (PortType::Midi, true));
        put (n, "midi_outputs", node->getNumPorts (PortType::Midi, false)); nodes.add (n);
    }
    for (int i = 0; i < graph.getNumConnections(); ++i)
    {
        const auto* arc = graph.getConnection (i); auto a = object();
        put (a, "source_node", (int64) arc->sourceNode); put (a, "source_port", (int) arc->sourcePort);
        put (a, "destination_node", (int64) arc->destNode); put (a, "destination_port", (int) arc->destPort); arcs.add (a);
    }
    put (result, "nodes", var (nodes)); put (result, "arcs", var (arcs)); return result;
}
void connect (GraphManager& manager, Processor& from, Processor& to, PortType type, int channel)
{
    require (manager.addConnection (from.nodeId, from.getPortForChannel (type, channel, false),
                                    to.nodeId, to.getPortForChannel (type, channel, true)),
             "Element refused required graph connection");
}
Slider* findSlider (Component& component)
{
    if (auto* slider = dynamic_cast<Slider*> (&component)) return slider;
    for (auto* child : component.getChildren()) if (auto* slider = findSlider (*child)) return slider;
    return nullptr;
}
Slider* namedParameterSlider (Component& component, const String& name)
{
    if (auto* label = dynamic_cast<Label*> (&component))
        if (label->getText() == name && label->getParentComponent() != nullptr)
            if (auto* slider = findSlider (*label->getParentComponent())) return slider;
    for (auto* child : component.getChildren())
        if (auto* slider = namedParameterSlider (*child, name)) return slider;
    return nullptr;
}
var exerciseParameterEditor (AudioProcessorEditor& editor, AudioPluginInstance& instance)
{
    for (auto* p : instance.getParameters())
    {
        auto* slider = namedParameterSlider (editor, p->getName (128));
        if (slider == nullptr || slider->getMinimum() != 0.0 || slider->getMaximum() != 1.0) continue;
        const double old = p->getValue();
        require (std::abs (slider->getValue() - old) < 1.0e-5, "Host editor slider initial binding mismatch");
        slider->setValue (old < 0.5 ? 0.75 : 0.25, sendNotificationSync); pump();
        const double edited = slider->getValue(), observed = p->getValue();
        require (std::abs (edited - old) > 0.01 && std::abs (edited - observed) < 1.0e-5,
                 "Host editor control failed to update actual plugin parameter");
        slider->setValue (old, sendNotificationSync); pump();
        require (std::abs (p->getValue() - old) < 1.0e-5, "Host editor control failed to restore initial value");
        auto witness = object(); put (witness, "id", parameterId (p)); put (witness, "name", p->getName (256));
        put (witness, "before", old); put (witness, "edited", edited); put (witness, "observed", observed);
        put (witness, "restored", p->getValue());
        put (witness, "method", "native generic-editor Slider::setValue(sendNotificationSync) -> existing UI callback -> plugin parameter");
        return witness;
    }
    return {};
}
using AfterNativeEdit = std::function<void(const std::vector<unsigned char>&)>;
#if JUCE_LINUX || JUCE_WINDOWS
// Read only the actual VST3 preset component chunk. Do not call author commands
// or setState: the only mutation is real native input to the advertised view.
std::vector<unsigned char> authoredComponent (AudioPluginInstance& instance, const File& path)
{
    auto* client = instance.getVST3Client();
    require (client != nullptr, "Native input witness requires actual VST3 client");
    const auto preset = client->getPreset();
    require (preset.getSize() >= 56 && preset.getSize() <= 8*1024*1024, "Unexpected VST3 preset length");
    require (path.replaceWithData (preset.getData(), preset.getSize()), "Cannot retain native state specimen");
    const auto* b = static_cast<const unsigned char*> (preset.getData());
    const auto n = preset.getSize();
    auto read = [&] (size_t off, unsigned bytes) {
        require (off <= n && bytes <= n-off, "Truncated VST3 preset index");
        uint64_t v=0;for(unsigned i=0;i<bytes;++i)v|=uint64_t(b[off+i])<<(8*i);return v;
    };
    require (std::memcmp(b,"VST3",4)==0, "Native preset magic");
    const auto list=read(40,8);
    require (list<=n-8 && std::memcmp(b+list,"List",4)==0, "Native preset chunk index");
    const auto count=read(list+4,4);
    require (count>0 && count<=64 && count<=(n-list-8)/20, "Native preset chunk count");
    std::vector<unsigned char> result;
    for(uint64_t i=0;i<count;++i) {
        const auto at=list+8+20*i;
        const auto offset=read(at+4,8), length=read(at+12,8);
        require(offset>=48 && offset<=list && length<=list-offset,"Invalid native preset chunk extent");
        if(std::memcmp(b+at,"Comp",4)==0) {
            require(result.empty() && length>=49,"Missing/duplicate native component");
            result.assign(b+offset,b+offset+length);
        }
    }
    require(result.size()>=49 && std::memcmp(result.data(),"FV01",4)==0 &&
            std::memcmp(result.data()+40,"PP01",4)==0,"Unexpected POLYPHONEME component wire");
    uint32_t size=0;for(unsigned i=0;i<4;++i)size|=uint32_t(result[4+i])<<(8*i);
    require(size==result.size()-8,"Malformed component length");
    return result;
}
uint32_t generation(const std::vector<unsigned char>& s)
{
    uint32_t g=0;for(unsigned i=0;i<4;++i)g|=uint32_t(s[44+i])<<(8*i);return g;
}
bool sameScore(const std::vector<unsigned char>& a,const std::vector<unsigned char>& b)
{
    return a.size()==b.size() && std::memcmp(a.data(),b.data(),44)==0 &&
           std::memcmp(a.data()+48,b.data()+48,a.size()-48)==0;
}
var nativeAuthoredInput (DocumentWindow& window, AudioPluginInstance& instance,const File& dir, const AfterNativeEdit& afterEdit)
{
    auto witness=object();
#if JUCE_WINDOWS
    put(witness,"method","same-process Win32 native window messages; actual VST3 component preset; displayed desktop pixel capture");
#else
    put(witness,"method","isolated X11 XTEST pointer click; actual VST3 component preset; root pixel capture");
#endif
    put(witness,"status","BLOCKED");
    try {
        require(window.getPeer()!=nullptr,"No native host peer");
        const auto peer=reinterpret_cast<std::uintptr_t>(window.getPeer()->getNativeHandle());
        mhac_native::Target target;
        // Allow real dispatch of the 300ms timer, then condition-based bounded discovery.
        for(int elapsed=0;elapsed<2000;elapsed+=50) {
            pump(50);
            if(elapsed<350)continue;
#if JUCE_WINDOWS
            // Full bounded topology snapshots on first and last discovery attempt.
            // Intermediate attempts retain the exact refusal stage.
            target=mhac_native::discover(peer,1040,745,elapsed==350 || elapsed==1950);
#else
            target=mhac_native::discover(peer,1040,745);
#endif
            if(target.window && mhac_native::capture(target,dir.getChildFile("native-before.ppm").getFullPathName().toStdString()))break;
            target={};
        }
        require(target.window!=0,"No unique mapped exact-size nonuniform native child");
        put(witness,"native_child",(int64)target.window);
        put(witness,"native_peer",(int64)peer);
        put(witness,"root_x",target.x);put(witness,"root_y",target.y);
        const auto callbacks=observedProcessCalls.load();
        const auto before=authoredComponent(instance,dir.getChildFile("native-before.vstpreset"));
#if JUCE_WINDOWS
        // C27: two activations could mutate the score, but did not identify
        // which activation did so. Prepare the actual pointer without a button
        // event, verify stopped state, then attempt exactly one activation.
        const auto captureFile=[&](const char* name) {
            return mhac_native::capture(target,dir.getChildFile(name).getFullPathName().toStdString());
        };
        const double originMs=Time::getMillisecondCounterHiRes();
        const auto observe=[&](const char* phase) {
            auto sample=object();
            put(sample,"elapsed_ms",Time::getMillisecondCounterHiRes()-originMs);
            put(sample,"callbacks",(int64)observedProcessCalls.load());
            put(witness,phase,sample);
        };
        const auto preparePointer=[&](int x,int y,const std::vector<unsigned char>& expected,
                                      const char* phase,const char* preset,const char* pixels) {
            observe(phase);
            require(mhac_native::hover(target,x,y,pump),"Native pointer readiness refused");
            require(captureFile(pixels),"Native pointer readiness capture failed");
            const auto ready=authoredComponent(instance,dir.getChildFile(preset));
            auto sample=object();
            put(sample,"elapsed_ms",Time::getMillisecondCounterHiRes()-originMs);
            put(sample,"generation",(int64)generation(ready));
            const auto count=observedProcessCalls.load();
            put(sample,"callbacks",(int64)count);
            put(sample,"component_unchanged",ready==expected);
            put(sample,"callbacks_unchanged",count==callbacks);
            put(witness,preset,sample);
            require(ready==expected && count==callbacks,"Pointer readiness changed stopped state");
        };
        put(witness,"before_generation",(int64)generation(before));
#endif
        const auto waitEdit=[&](const std::vector<unsigned char>& previous,const char* file) {
            std::vector<unsigned char> current;
            for(int elapsed=0;elapsed<2000;elapsed+=50) {
                pump(50);
                current=authoredComponent(instance,dir.getChildFile(file));
                if(generation(current)!=generation(previous))break;
            }
#if JUCE_WINDOWS
            if(!(generation(previous)<UINT32_MAX && generation(current)==generation(previous)+1)) {
                const bool editing=std::strcmp(file,"native-edited.vstpreset")==0;
                put(witness,editing?"edited_generation":"undone_generation",(int64)generation(current));
                put(witness,"windows_timeout_capture",captureFile(editing?"native-edit-timeout.ppm":"native-undo-timeout.ppm"));
                put(witness,"windows_timeout_callbacks_unchanged",observedProcessCalls.load()==callbacks);
                // Keep the original timed-out snapshot and its failed gate.
                // Observe late publication without a second authored click.
                observe(editing?"edit_timeout":"undo_timeout");
                if(current==previous && observedProcessCalls.load()==callbacks) {
                    pump(2000);
                    const bool pixels=captureFile(editing?"native-edit-late.ppm":"native-undo-late.ppm");
                    const auto late=authoredComponent(instance,dir.getChildFile(editing?"native-edit-late.vstpreset":"native-undo-late.vstpreset"));
                    const auto count=observedProcessCalls.load();
                    auto sample=object();
                    put(sample,"elapsed_ms",Time::getMillisecondCounterHiRes()-originMs);
                    put(sample,"generation",(int64)generation(late));
                    put(sample,"component_unchanged",late==previous);
                    put(sample,"callbacks",(int64)count);
                    put(sample,"callbacks_unchanged",count==callbacks);
                    put(sample,"pixels",pixels);
                    put(witness,editing?"windows_late_edit":"windows_late_undo",sample);
                }
            }
#endif
            require(generation(previous)<UINT32_MAX && generation(current)==generation(previous)+1,
                    "No exact next authored generation from native control");
            return current;
        };
#if JUCE_WINDOWS
        preparePointer(392,709,before,"edit_hover_start","native-edit-ready.vstpreset","native-edit-ready.ppm");
        observe("edit_click_start");
        const bool hingeReleased=mhac_native::click(target,392,709,pump);
        observe("edit_click_end");
        put(witness,"windows_postclick_capture",captureFile("native-postclick.ppm"));
        require(hingeReleased,"Hinge Hocket native click refused");
#else
        require(mhac_native::click(target,392,709,pump),"Hinge Hocket native click refused");
#endif
        const auto edited=waitEdit(before,"native-edited.vstpreset");
#if JUCE_WINDOWS
        observe("edit_observed");
#endif
        put(witness,"before_generation",(int64)generation(before));
        put(witness,"edited_generation",(int64)generation(edited));
        require(!sameScore(before,edited) && std::memcmp(before.data()+8,edited.data()+8,32)==0,
                "Native edit did not change score or changed unrelated parameters");
        require(mhac_native::capture(target,dir.getChildFile("native-edited.ppm").getFullPathName().toStdString()),"Edited root capture missing");
        // Receipt and repaint may lag the component update; allow actual message dispatch.
        pump(400);
        // Optional successor witness: persist the actual authored edit through the native host before undo.
        if (afterEdit) afterEdit(edited);
#if JUCE_WINDOWS
        preparePointer(477,129,edited,"undo_hover_start","native-undo-ready.vstpreset","native-undo-ready.ppm");
        observe("undo_click_start");
        require(mhac_native::click(target,477,129,pump),"Undo native click refused");
        observe("undo_click_end");
#else
        require(mhac_native::click(target,477,129,pump),"Undo native click refused");
#endif
        const auto undone=waitEdit(edited,"native-undone.vstpreset");
#if JUCE_WINDOWS
        observe("undo_observed");
#endif
        put(witness,"undone_generation",(int64)generation(undone));
        require(sameScore(before,undone),"Undo did not restore exact score/parameter bytes excluding generation");
        require(mhac_native::capture(target,dir.getChildFile("native-undone.ppm").getFullPathName().toStdString()),"Undo root capture missing");
        require(observedProcessCalls.load()==callbacks,"Unexpected audio processing during stopped editor input");
        put(witness,"status","OBSERVED");put(witness,"detail","Actual native edit and undo changed/restored component score; independent native dispatch and teardown audit required");
    } catch(const std::exception& e) { put(witness,"detail",String(e.what())); }
    return witness;
}
#endif

void editorSmoke (const Node& node, AudioPluginInstance& instance, const var& spec, var& report, const File& outDir, const AfterNativeEdit& afterEdit)
{
    auto checks = field (report, "checks");
    if (! (bool) field (spec, "exercise_editor"))
    {
        put (checks, "editor", check ("SKIP", "Case did not request actual editor lifecycle")); return;
    }
#if JUCE_LINUX
    if (SystemStats::getEnvironmentVariable ("DISPLAY", {}).isEmpty())
    {
        put (checks, "editor", check ("BLOCKED", "No X11 DISPLAY is available for actual graphical editor qualification")); return;
    }
#endif
    const bool custom = instance.hasEditor();
    auto editor = NodeEditorFactory::createAudioProcessorEditor (node);
    require (editor != nullptr, "Element's actual node editor factory failed");
    DocumentWindow window ("MHAC Element qualification", Colours::darkgrey, DocumentWindow::allButtons);
    window.setUsingNativeTitleBar (true); window.setContentNonOwned (editor.get(), true);
    window.centreWithSize (jmax (320, editor->getWidth()), jmax (200, editor->getHeight()));
    window.setVisible (true); pump (100);
    const bool wrapperShowing = editor->isShowing();
    require (wrapperShowing, "Created plugin editor is not showing");
    const auto initial = editor->getBounds();
    // Exercise wrapper sizing, focus, repaint and removal. Native VST3 attachment
    // and plugin-owned control editing need their own observed witnesses.
    editor->grabKeyboardFocus(); editor->repaint(); pump (60);
    auto interaction = custom ? var() : exerciseParameterEditor (*editor, instance);
#if JUCE_LINUX || JUCE_WINDOWS
#if JUCE_WINDOWS
    if (custom && text(spec,"case_id")=="r14-polyphoneme-windows-x64-element-native-input-48k-256")
#else
    if (custom && text(spec,"case_id")=="m5-polyphoneme-linux-x86_64-element-native-input-48k-256")
#endif
    {
        auto native = nativeAuthoredInput(window,instance,outDir,afterEdit);
        put(report,"native_authored_input",native);
        // Keep aggregate editor BLOCKED until actual dispatch, attachment and teardown
        // are adjudicated from the new native campaign. No wrapper-only PASS.
    }
#endif
    const auto shot = editor->createComponentSnapshot (editor->getLocalBounds());
    auto png = outDir.getChildFile ("editor.png").createOutputStream();
    require (png != nullptr && PNGImageFormat().writeImageToStream (shot, *png), "Editor screenshot write failed");
    png.reset(); window.setVisible (false); window.clearContentComponent(); editor.reset(); pump();
    auto witness = object(); put (witness, "custom", custom); put (witness, "width", initial.getWidth());
    put (witness, "kind", custom ? "advertised_custom_editor_wrapper" : "element_generic_parameter_editor");
    put (witness, "height", initial.getHeight()); put (witness, "screenshot", outDir.getChildFile ("editor.png").getFullPathName());
    if (custom)
    {
        put (witness, "custom_editor_advertised", true);
        put (witness, "wrapper_showing", wrapperShowing);
        put (witness, "native_attachment", check ("BLOCKED", "JUCE keeps IPlugView::attached success private; wrapper visibility does not attest native attachment"));
    }
    put (witness, "interaction", interaction.isVoid() ? var (custom ? "JUCE wrapper show/focus/repaint/close; native attachment and plugin control editing not verified"
                                                                   : "attachment/focus/repaint/close; plugin control editing not exercised") : interaction);
    put (witness, "creation_path", "element::NodeEditorFactory::createAudioProcessorEditor");
    put (witness, "capture_limit", "JUCE component snapshot may omit plugin-native child window pixels; no visual contents assertion");
    put (report, "editor", witness);
    // JUCE may retain a visible VST3 wrapper when IPlugView::attached fails.
    // Its private attachedCalled flag is not exposed through AudioProcessorEditor.
    // Keep the advertised custom-editor attempt without promoting wrapper visibility.
    if (custom)
        put (checks, "editor", check ("BLOCKED", "Plugin advertises a custom editor; returned visible wrapper exercised, native attachment result is not observed"));
    else
        pass (report, "editor", "Actual Element generic parameter editor attached/shown/focused/closed");
    put (checks, "custom_plugin_editor", check (custom ? "BLOCKED" : "SKIP", custom ? "Native custom-editor attachment is not independently observed" : "Plugin does not provide a custom editor; native host inspector is separate"));
    put (checks, "editor_control_interaction", interaction.isVoid() ? check ("BLOCKED", "No applicable plugin-control interaction recipe")
                                                                    : check ("PASS", "Actual host editor slider changed the observed plugin parameter, then restored it"));
}
var render (GraphNode& graph, AudioPluginInstance& instance, const var& spec, const File& outDir)
{
    const int frameCount = field (spec, "frame_count"), blockSize = field (spec, "block_size");
    const double sampleRate = field (spec, "sample_rate");
    require (frameCount > 0 && frameCount <= 4800000 && blockSize > 0 && blockSize <= 8192, "Invalid bounded render dimensions");
    const auto signal = field (spec, "input_signal"); const auto signalType = text (signal, "type");
    const double amplitude = field (signal, "amplitude"), frequency = field (signal, "frequency");
    require (signalType == "silence" || signalType == "sine" || signalType == "impulse" || signalType == "noise", "Unsupported input signal");
    require (std::isfinite (amplitude) && std::abs (amplitude) <= 1, "Invalid bounded input amplitude");
    if (signalType == "sine") require (std::isfinite (frequency) && frequency > 0 && frequency < sampleRate / 2, "Invalid sine frequency");
    uint32_t randomState = (uint32_t) (int) field (signal, "seed");
    if (randomState == 0) randomState = 1;
    const auto events = array (field (spec, "stimuli"));
    for (const auto& event : events)
    {
        const int frame = field (event, "frame"); const auto type = text (event, "type");
        require (frame >= 0 && frame < frameCount, "Stimulus lies outside the rendered interval");
        if (type == "parameter")
        {
            const double value = field (event, "value");
            require (frame % blockSize == 0 && std::isfinite (value) && value >= 0 && value <= 1,
                     "Parameter stimulus must be normalized and block aligned");
            parameter (instance, text (event, "id"));
            continue;
        }
        const int channel = field (event, "channel");
        require (channel >= 1 && channel <= 16, "MIDI channel must be between 1 and 16");
        if (type == "note_on" || type == "note_off")
        {
            const int note = field (event, "note"); const double velocity = field (event, "velocity");
            require (note >= 0 && note <= 127 && std::isfinite (velocity) && velocity >= 0 && velocity <= 1, "Invalid MIDI note or velocity");
        }
        else if (type == "cc")
        {
            const int controller = field (event, "controller"), value = field (event, "value");
            require (controller >= 0 && controller <= 127 && value >= 0 && value <= 127, "Invalid MIDI controller or value");
        }
        else throw std::runtime_error ("Unsupported deterministic stimulus type");
    }
    AudioBuffer<float> audio (2, blockSize), cv (2, blockSize), rendered (2, frameCount);
    rendered.clear(); double sumSquares = 0, peak = 0, inputPeak = 0; bool finite = true;
    const auto callsBefore = observedProcessCalls.load(), framesBefore = observedProcessFrames.load();
    const auto midiEventsBefore = observedInputMidiEvents.load();
    for (int start = 0; start < frameCount; start += blockSize)
    {
        const int count = jmin (blockSize, frameCount - start); audio.clear(); cv.clear(); MidiBuffer midi;
        for (int j = 0; j < count; ++j)
        {
            double value = 0;
            if (signalType == "sine") value = amplitude * std::sin (MathConstants<double>::twoPi * frequency * (start + j) / sampleRate);
            else if (signalType == "impulse" && start + j == 0) value = amplitude;
            else if (signalType == "noise")
            {
                randomState ^= randomState << 13; randomState ^= randomState >> 17; randomState ^= randomState << 5;
                value = amplitude * ((double) randomState / 2147483648.0 - 1.0);
            }
            audio.setSample (0, j, (float) value); audio.setSample (1, j, (float) value);
        }
        for (const auto& e : events)
        {
            const int frame = field (e, "frame"); if (frame < start || frame >= start + count) continue;
            const auto type = text (e, "type"); const int channel = field (e, "channel"), note = field (e, "note");
            if (type == "note_on") midi.addEvent (MidiMessage::noteOn (channel, note, (float) (double) field (e, "velocity")), frame - start);
            else if (type == "note_off") midi.addEvent (MidiMessage::noteOff (channel, note), frame - start);
            else if (type == "cc") midi.addEvent (MidiMessage::controllerEvent (channel, (int) field (e, "controller"), (int) field (e, "value")), frame - start);
            else if (type == "parameter")
            {
                require (frame == start, "Element v1 parameter automation requires a processing-block boundary");
                auto* p = parameter (instance, text (e, "id")); p->beginChangeGesture();
                p->setValueNotifyingHost ((float) (double) field (e, "value")); p->endChangeGesture();
            }
            else throw std::runtime_error ("Unsupported deterministic stimulus type");
        }
        inputPeak = jmax (inputPeak, (double) audio.getMagnitude (0, count));
        RenderContext context (audio, cv, midi, count); graph.render (context);
        for (int c = 0; c < 2; ++c) for (int j = 0; j < count; ++j)
        {
            const double value = audio.getSample (c, j); finite &= std::isfinite (value);
            sumSquares += value * value; peak = jmax (peak, std::abs (value)); rendered.setSample (c, start + j, (float) value);
        }
    }
    const auto nativeCalls = observedProcessCalls.load() - callsBefore;
    const auto nativeFrames = observedProcessFrames.load() - framesBefore;
    const double rms = std::sqrt (sumSquares / (frameCount * 2));
    const auto wav = outDir.getChildFile ("render.wav"); wav.deleteFile();
    std::unique_ptr<OutputStream> stream = wav.createOutputStream(); require (stream != nullptr, "Cannot create audio specimen");
    WavAudioFormat format;
    auto options = AudioFormatWriterOptions().withSampleRate (sampleRate).withNumChannels (2).withBitsPerSample (32)
                       .withSampleFormat (AudioFormatWriterOptions::SampleFormat::floatingPoint);
    auto writer = format.createWriterFor (stream, options);
    require (writer != nullptr && writer->writeFromAudioSampleBuffer (rendered, 0, frameCount), "Cannot write audio specimen");
    writer.reset();
    auto result = object(); put (result, "frames", frameCount); put (result, "channels", 2);
    put (result, "native_process_calls", (int64) nativeCalls); put (result, "native_processed_frames", (int64) nativeFrames);
    put (result, "native_input_midi_events", (int64) (observedInputMidiEvents.load() - midiEventsBefore));
    put (result, "input_peak", inputPeak);
    put (result, "sample_rate", sampleRate); put (result, "finite", finite);
    put (result, "rms", std::isfinite (rms) ? var (rms) : var());
    put (result, "peak", std::isfinite (peak) ? var (peak) : var());
    put (result, "wav_path", wav.getFullPathName()); return result;
}

void execute (const var& spec, const String& phase, var& report, const File& output)
{
    require (phase == "save" || phase == "restore", "Phase must be save or restore");
    require ((int) field (spec, "schema_version") == 1, "Unsupported case schema");
    require (text (spec, "invocation_id").isNotEmpty(), "Unique invocation_id is required");
    const auto module = File (text (spec, "module_path"));
    require (module.exists(), "Exact extracted module path does not exist");
    const auto outputDir = output.getParentDirectory(); require (outputDir.createDirectory().wasOk(), "Cannot create output directory");
    const auto sessionFile = File (text (spec, "native_session_path"));
    require (sessionFile.hasFileExtension ("els"), "Element native session must use .els extension");
    const auto persistenceMode = text (spec, "post_edit_persistence_mode");
    const bool captureEdited = persistenceMode == "capture", restoreEdited = persistenceMode == "restore";
    require (persistenceMode.isEmpty() || captureEdited || restoreEdited, "Unknown post-edit persistence mode");
    if (persistenceMode.isNotEmpty())
    {
#if JUCE_WINDOWS
        require (text(spec,"case_id") == "r14-polyphoneme-windows-x64-element-native-input-48k-256"
                 && ((captureEdited && phase == "save" && (bool) field(spec,"exercise_editor") && sessionFile.getFileName() == "audition.els")
                     || (restoreEdited && phase == "restore" && !(bool) field(spec,"exercise_editor") && sessionFile.getFileName() == "edited.els")),
                 "Post-edit persistence outside declared Windows Element phase");
#else
        require (false, "Post-edit persistence is Windows Element only");
#endif
    }
    auto restorationWitness = object();
    const double sampleRate = field (spec, "sample_rate"); const int blockSize = field (spec, "block_size");
    require (sampleRate >= 8000 && sampleRate <= 192000 && blockSize > 0 && blockSize <= 8192, "Unsupported play configuration");
    const auto setupMode = text (spec, "state_setup");
    const bool nativeInitialMidiSetup = setupMode == "one_silent_processing_block_with_native_initial_midi";
    require (setupMode.isEmpty() || setupMode == "one_silent_processing_block" || nativeInitialMidiSetup,
             "Unsupported explicit state setup policy");
    if (nativeInitialMidiSetup)
    {
        const auto declaredElementMidi = field (field (spec, "state_setup_midi_by_host"), "element");
        require (declaredElementMidi.isArray() && declaredElementMidi.getArray()->isEmpty(),
                 "Element native-initialization scenario requires an explicitly empty MIDI expectation");
    }
    const bool activeStateSetup = setupMode.isNotEmpty();
    auto setupEvidence = object(); Array<var> setupOrder;
    if (activeStateSetup)
    {
        put (setupEvidence, "mode", setupMode);
        put (setupEvidence, "timing", phase == "save" ? "before_native_save" : "after_native_restore_and_parameter_verification");
        put (report, "state_setup", setupEvidence);
    }
    const auto recordSetupStage = [&] (const char* stage)
    {
        if (activeStateSetup) { setupOrder.add (stage); put (setupEvidence, "order", var (setupOrder)); }
    };
    const auto channels = field (spec, "channels"); const int inputs = field (channels, "input"), outputs = field (channels, "output");
    require ((inputs == 0 || inputs == 2) && outputs == 2, "Element first slice accepts zero/stereo input and stereo output only");

    const auto isolatedRoot = SystemStats::getEnvironmentVariable ("MHAC_QUALIFICATION_ROOT", {});
    require (File::isAbsolutePath (isolatedRoot), "Absolute MHAC_QUALIFICATION_ROOT required for native settings isolation");
    Context context (RunMode::Standalone); // No services activation or hardware audio device.
    PropertiesFile::Options settingsOptions;
    settingsOptions.applicationName = "Element-MHAC"; settingsOptions.filenameSuffix = "conf";
    settingsOptions.folderName = File (isolatedRoot).getChildFile ("settings").getFullPathName();
    settingsOptions.storageFormat = PropertiesFile::storeAsXML;
    context.settings().setStorageParameters (settingsOptions);
    auto& plugins = context.plugins(); plugins.setPlayConfig (sampleRate, blockSize);
    auto* format = plugins.getAudioPluginFormat ("VST3"); require (format != nullptr, "Element has no VST3 format");
    OwnedArray<PluginDescription> found; format->findAllTypesForFile (found, module.getFullPathName());
    const auto wanted = field (spec, "plugin"); PluginDescription selected; int matches = 0;
    for (const auto* description : found)
    {
        if (description->name == text (wanted, "name")) { selected = *description; ++matches; }
    }
    require (matches == 1, "Exact module discovery did not yield exactly one expected named class");
    require (File (selected.fileOrIdentifier) == module, "Scanner returned a different module path");
    plugins.addToKnownPlugins (selected);
    pass (report, "discovery", "Element PluginManager VST3 format scanned only the exact extracted bundle");
    ProcessorPtr owner (new GraphNode (context)); auto& graph = *static_cast<GraphNode*> (owner.get());
    graph.prepareToRender (sampleRate, blockSize); GraphManager manager (graph, plugins);
    Node model;
    if (phase == "restore")
    {
        require (sessionFile.existsAsFile(), "Native session absent in fresh restore process");
        const auto data = Session::readFromFile (sessionFile);
        require (data.isValid() && context.session()->loadData (data), "Malformed or incompatible native Element session");
        require (context.session()->getNumGraphs() == 1, "Native session graph count mismatch");
        model = context.session()->getGraph (0);
        recordSetupStage ("native_session_loaded");
    }
    else
    {
        model = Node::createDefaultGraph ("MHAC " + text (spec, "case_id"));
        context.session()->setName ("MHAC " + text (spec, "case_id")); context.session()->addGraph (model, true);
    }
    manager.setNodeModel (model);
    const uint32 pluginNodeId = phase == "save" ? manager.addNode (&selected, 0.5, 0.5, 100) : 100;
    auto* node = graph.getNodeForId (pluginNodeId);
    require (node != nullptr && ! manager.getNodeModelForId (pluginNodeId).isMissing(), "Element substituted a missing-plugin placeholder");
    auto* instance = node->getAudioPluginInstance(); require (instance != nullptr, "Element graph node is not a real audio plugin instance");
    // Observe continuously from the actual instance, including any unexpected
    // graph callback before the declared setup. Each render reports deltas.
    observedProcessor.store (static_cast<AudioProcessor*> (instance));
    struct ResetObservedProcessor { ~ResetObservedProcessor() { observedProcessor.store (nullptr); } } resetObservedProcessor;
    PluginDescription actual; instance->fillInPluginDescription (actual);
    // JUCE's runtime description names the actual module file: Windows searches
    // the bundle recursively and Linux resolves Contents/<arch>-linux/*.so.
    // Preserve that observation before any assertion; accept only the exact
    // supplied bundle or its one explicitly declared, hash-verified binary.
    put (report, "loaded_module_path", actual.fileOrIdentifier);
    const auto actualFile = File (actual.fileOrIdentifier);
    const auto binaryRelative = text (spec, "module_binary");
    File declaredBinary;
    if (binaryRelative.isNotEmpty())
    {
        const auto parts = StringArray::fromTokens (binaryRelative, "/", {});
        require (! File::isAbsolutePath (binaryRelative) && ! binaryRelative.containsChar ('\\')
                     && ! binaryRelative.containsChar (':') && ! parts.contains ("..") && ! parts.contains ("."),
                 "Declared module binary must be a confined relative payload path");
        declaredBinary = module.getChildFile (binaryRelative);
    }
    const bool bundlePath = actualFile == module;
    const bool binaryPath = binaryRelative.isNotEmpty() && declaredBinary.existsAsFile() && actualFile == declaredBinary;
    put (report, "loaded_path_kind", bundlePath ? "bundle" : binaryPath ? "declared_binary" : "unexpected");
    require (bundlePath || binaryPath, "Instantiated plugin path differs from exact distribution bundle and declared binary");
    const auto cid = componentId (*instance), controller = controllerId (*instance);
    require (cid == text (wanted, "class_id").toUpperCase(), "Actual instantiated VST3 processor CID mismatch");
    if (text (wanted, "controller_id").isNotEmpty()) require (controller == text (wanted, "controller_id").toUpperCase(), "Actual controller CID mismatch");
    const auto type = actual.isInstrument ? String ("instrument") : String ("effect");
    require (type == text (wanted, "type"), "Instantiated plugin category mismatch");
    require (instance->getTotalNumInputChannels() == inputs && instance->getTotalNumOutputChannels() == outputs, "Actual loaded audio layout differs from contract");
    auto pluginReport = object(); put (pluginReport, "name", actual.name); put (pluginReport, "class_id", cid);
    put (pluginReport, "controller_id", controller); put (pluginReport, "type", type);
    put (pluginReport, "latency_samples", instance->getLatencySamples()); put (pluginReport, "tail_seconds", instance->getTailLengthSeconds());
    pass (report, "identity", "Runtime VST3 preset processor CID, component controller CID, category and exact loaded path verified");
    // Preserve actual identity and the full inventory even when restoration
    // fails before the later success assertions.
    put (pluginReport, "parameters", parameters (*instance)); put (report, "plugin", pluginReport);
    if (phase == "restore") put (report, "topology", topology (graph));
#if JUCE_WINDOWS
    if (restoreEdited)
    {
        put(restorationWitness,"callbacks_before",(int64)observedProcessCalls.load());
        put(report,"post_edit_restore",restorationWitness);
        require(observedProcessCalls.load()==0 && observedProcessFrames.load()==0,
                "Unexpected processing before edited-state observation");
        authoredComponent(*instance,outputDir.getChildFile("restored-before.vstpreset"));
    }
#endif
    const bool authoredPresetCase = text (spec, "case_id") == "m5-polyphoneme-linux-element-hinge-hocket-preset";
    if (authoredPresetCase)
    {
#if JUCE_LINUX
        auto witness = object(); put (report, "preset_import", witness);
        put (witness, "attempted", phase == "save");
        put (witness, "pre_callback_count", (int64) observedProcessCalls.load());
        require (observedProcessCalls.load() == 0 && observedProcessFrames.load() == 0,
                 "Unexpected processing before standard preset observation");
        if (phase == "save")
        {
            const File input (text (spec, "authored_preset_path"));
            MemoryBlock raw;
            require (File::isAbsolutePath (input.getFullPathName()) && input.existsAsFile()
                     && input.getSize() == 7333 && input.loadFileAsData (raw)
                     && raw.getSize() == 7333, "Exact authored preset missing or wrong length");
            authoredComponent (*instance, outputDir.getChildFile ("preset-default.vstpreset"));
            put (witness, "parameters_before", parameters (*instance));
            auto* client = instance->getVST3Client();
            require (client != nullptr, "No native VST3 client for preset import");
            const bool accepted = client->setPreset (raw);
            put (witness, "api_success", accepted);
            authoredComponent (*instance, outputDir.getChildFile ("preset-imported.vstpreset"));
            put (witness, "parameters_after", parameters (*instance));
            require (accepted, "Actual VST3Client::setPreset rejected authored preset");
        }
        else
        {
            require (text (spec, "authored_preset_path").isEmpty(), "Fresh restore received source preset");
            authoredComponent (*instance, outputDir.getChildFile ("preset-restored.vstpreset"));
        }
        put (witness, "post_callback_count", (int64) observedProcessCalls.load());
        require (observedProcessCalls.load() == 0 && observedProcessFrames.load() == 0,
                 "Unexpected processing during standard preset observation");
#else
        require (false, "Authored preset fixture is Linux Element only");
#endif
    }
    verifyParameters (*instance, spec, phase == "restore" || authoredPresetCase, report); pump();
    put (pluginReport, "parameters", parameters (*instance)); put (report, "plugin", pluginReport);
    put (report, "parameter_observation_phase", "before_render");
    pass (report, "parameters", authoredPresetCase ? "Observed authored preset parameter values without reapplying fixture settings" : phase == "restore" ? "Stable parameter IDs/names and values restored without applying case settings" : "Stable parameter IDs/names and normalized configuration verified");
    recordSetupStage (phase == "save" ? "initial_parameters_verified" : "restored_parameters_verified");
    if (phase == "save")
    {
        auto* audioIn = graph.getNodeForId (1); auto* audioOut = graph.getNodeForId (2); auto* midiIn = graph.getNodeForId (3);
        require (audioIn && audioOut && midiIn, "Element default graph has missing IO nodes");
        if (inputs == 2) for (int c = 0; c < 2; ++c) connect (manager, *audioIn, *node, PortType::Audio, c);
        for (int c = 0; c < 2; ++c) connect (manager, *node, *audioOut, PortType::Audio, c);
        if (node->getNumPorts (PortType::Midi, true) > 0) connect (manager, *midiIn, *node, PortType::Midi, 0);
    }
    graph.rebuild();
    require (graph.isEnabled() && ! graph.isSuspended() && ! graph.isMuted(), "Native root graph is disabled, bypassed or muted");
    require (node->isEnabled() && ! node->isSuspended() && ! node->isMuted()
                 && ! instance->isSuspended() && node->getOversamplingFactor() == 1,
             "Actual plugin graph node is disabled, bypassed, muted, suspended or unexpectedly oversampled");
    const int expectedArcs = outputs + inputs + (node->getNumPorts (PortType::Midi, true) > 0 ? 1 : 0);
    require (graph.getNumNodes() == 5 && graph.getNumConnections() == expectedArcs, "Native graph topology mismatch");
    for (int i = 0; i < model.getNumNodes(); ++i) require (! model.getNode (i).isMissing(), "Session contains a placeholder");
    put (report, "topology", topology (graph)); pass (report, "topology", "Actual Element model/engine node and routing counts verified");
#if JUCE_WINDOWS
    if (restoreEdited)
    {
        put(restorationWitness,"callbacks_ready",(int64)observedProcessCalls.load());
        require(observedProcessCalls.load()==0 && observedProcessFrames.load()==0,
                "Unexpected processing during edited graph reconstruction");
        authoredComponent(*instance,outputDir.getChildFile("restored-ready.vstpreset"));
    }
#endif
    if (activeStateSetup)
    {
        put (setupEvidence, "parameters_before", parameters (*instance));
        put (setupEvidence, "native_process_calls_before", (int64) observedProcessCalls.load());
        require (observedProcessCalls.load() == 0 && observedProcessFrames.load() == 0,
                 "Undeclared native graph processing occurred before explicit state setup");
        put (setupEvidence, "stimulus_parameter_event_count", 0);
        auto silent = object(); put (silent, "type", "silence"); put (silent, "amplitude", 0.0);
        auto setupCase = object(); put (setupCase, "sample_rate", sampleRate);
        put (setupCase, "block_size", blockSize); put (setupCase, "frame_count", blockSize);
        put (setupCase, "input_signal", silent); put (setupCase, "stimuli", var (Array<var>()));
        const auto setupDirectory = outputDir.getChildFile ("state-setup");
        require (setupDirectory.createDirectory().wasOk(), "Cannot create explicit state-setup specimen directory");
        const auto setupAudio = render (graph, *instance, setupCase, setupDirectory);
        put (setupEvidence, "audio", setupAudio);
        put (setupEvidence, "input_peak", field (setupAudio, "input_peak"));
        put (setupEvidence, "midi_event_count", field (setupAudio, "native_input_midi_events"));
        if (nativeInitialMidiSetup)
            put (setupEvidence, "native_input_midi_total_count", field (setupAudio, "native_input_midi_events"));
        put (setupEvidence, "native_process_calls_after", (int64) observedProcessCalls.load());
        recordSetupStage ("silent_native_callback");
        require (observedProcessCalls.load() == 1 && observedProcessFrames.load() == (uint64_t) blockSize
                     && (int64) field (setupAudio, "native_process_calls") == 1
                     && (int64) field (setupAudio, "native_processed_frames") == blockSize
                     && (bool) field (setupAudio, "finite"),
                 "Explicit state setup did not complete exactly one finite native plugin callback");
        require ((double) field (setupAudio, "input_peak") == 0.0 && (int64) field (setupAudio, "native_input_midi_events") == 0,
                 "Explicit silent state setup received audio or MIDI input");
        if (nativeInitialMidiSetup)
        {
            // The graphbuilder observer counted the actual plugin input buffer
            // before processBlock. An observed count of zero proves an empty
            // sequence; never echo the declared sequence as an observation.
            put (setupEvidence, "native_input_midi_messages", var (Array<var>()));
            put (setupEvidence, "native_input_midi_overflow", false);
        }
        pass (report, "state_setup", "One declared silent/no-MIDI native callback observed separately from primary rendering");
    }
    else
    {
        require (observedProcessCalls.load() == 0 && observedProcessFrames.load() == 0,
                 "Stopped-state scenario performed undeclared native graph processing before saving or primary rendering");
    }
#if JUCE_WINDOWS
    if (restoreEdited)
    {
        put(restorationWitness,"callbacks_after_setup",(int64)observedProcessCalls.load());
        require(activeStateSetup && observedProcessCalls.load()==1 && observedProcessFrames.load()==(uint64_t)blockSize,
                "Edited restoration must use exactly the declared silent setup callback");
        authoredComponent(*instance,outputDir.getChildFile("restored-after-setup.vstpreset"));
        put(restorationWitness,"status","OBSERVED");
    }
#endif
    if (phase == "save")
    {
        // Original cases save before any callback. Explicit active-state cases
        // save after their separately witnessed silent block. Fresh restore
        // must reproduce the native parameters without receiving them again.
#if JUCE_LINUX
        if (authoredPresetCase)
            authoredComponent (*instance, outputDir.getChildFile ("preset-before-session.vstpreset"));
#endif
        manager.savePluginStates(); require (sessionFile.getParentDirectory().createDirectory().wasOk(), "Cannot create session directory");
        require (context.session()->writeToFile (sessionFile), "Element native session save failed");
        require (context.session()->createXml()->writeTo (outputDir.getChildFile ("session-inspect.xml")), "Native state inspection output failed");
        recordSetupStage ("native_session_saved");
    }
    put (report, "native_session_path", sessionFile.getFullPathName());
    pass (report, "state", phase == "save" ? (activeStateSetup ? "Native .els saved after one explicitly declared silent callback; stopped-save cases remain separate"
                                                                              : "Stopped native .els saved before processing; cross-process comparison belongs to orchestrator")
                                             : "Native .els decoded and graph/state reconstructed in this fresh process");
    put (report, "audio", render (graph, *instance, spec, outputDir));
    recordSetupStage ("primary_render");
    // Preserve the measured waveform and metrics even when a deliberate
    // processing negative is refused. The observer is independent of signal
    // limits, so nonzero host passthrough cannot count as a successful callback.
    const auto audioResult = field (report, "audio");
    const int frameCount = field (spec, "frame_count");
    require ((int64) field (audioResult, "native_process_calls") == (frameCount + blockSize - 1) / blockSize
                 && (int64) field (audioResult, "native_processed_frames") == frameCount,
             "Native Element graph did not complete the expected actual plugin process callbacks");
    require ((bool) field (audioResult, "finite"), "Element graph emitted non-finite audio");
    const auto expected = field (spec, "expected");
    const double rms = field (audioResult, "rms"), peak = field (audioResult, "peak");
    if (! field (expected, "rms_min").isVoid()) require (rms >= (double) field (expected, "rms_min"), "Output RMS below case-specific lower bound");
    if (! field (expected, "rms_max").isVoid()) require (rms <= (double) field (expected, "rms_max"), "Output RMS above case-specific upper bound");
    if (! field (expected, "peak_max").isVoid()) require (peak <= (double) field (expected, "peak_max"), "Output peak above case-specific upper bound");
    auto postRender = object(); put (postRender, "parameters", parameters (*instance));
    put (report, "post_render_plugin", postRender);
    pass (report, "processing", "Exact block/frame callback counts witnessed after actual plugin processing in Element GraphNode renderer");
    auto evidence = object(); put (evidence, "host_source_sha", MHAC_ELEMENT_SOURCE_SHA);
    put (evidence, "mode", "instrumented-host"); put (evidence, "native_engine", "element::GraphNode::render");
    put (evidence, "plugin_factory", "element::PluginManager::createGraphNode via GraphManager");
    put (evidence, "session_codec", "element::Session::writeToFile/readFromFile (gzip ValueTree .els)");
    put (evidence, "identity", "actual AudioPluginInstance VST3Client preset and IComponent");
    put (evidence, "process_witness", "generated graphbuilder.cpp observer after actual instance processBlock returns; bypass excluded");
    put (evidence, "graph_enabled", graph.isEnabled()); put (evidence, "node_enabled", node->isEnabled());
    put (evidence, "node_bypassed", node->isSuspended()); put (evidence, "plugin_suspended", instance->isSuspended());
    put (evidence, "physical_audio_device", false); put (evidence, "stock_application", false); put (report, "evidence", evidence);
    // UI edits are deliberately after native save and all audio/state
    // observations. Re-editing before each render could reset hidden state in
    // both processes and mask a failed native restoration.
    put (report, "editor_observation_phase", "after_core_state_and_audio_observations");
    // Xlib can terminate the process without unwinding C++ exceptions. Preserve
    // measured core evidence before entering native UI code, but never let this
    // incomplete checkpoint count as a successfully completed host phase.
    put (report, "status", "FAIL");
    put (report, "completion_state", "CORE_COMPLETE_EDITOR_PENDING");
    put (report, "error", "Incomplete host phase: core observations preserved; editor lifecycle and cleanup pending");
    require (output.replaceWithText (JSON::toString (report, true)), "Cannot preserve pre-editor failure checkpoint");
    AfterNativeEdit afterEdit;
#if JUCE_WINDOWS
    if (captureEdited)
    {
        afterEdit = [&] (const std::vector<unsigned char>& edited)
        {
            auto receipt = object();
            put(report,"post_edit_capture",receipt);
            const auto count = observedProcessCalls.load(), frames = observedProcessFrames.load();
            put(receipt,"callbacks_before",(int64)count);
            const auto editedFile = sessionFile.getSiblingFile("edited.els");
            require(!editedFile.exists(),"Edited session destination already exists");
            MemoryBlock original, after;
            require(sessionFile.loadFileAsData(original),"Cannot read original native project");
            manager.savePluginStates();
            require(context.session()->writeToFile(editedFile),"Native post-edit session save failed");
            require(sessionFile.loadFileAsData(after) && original == after,"Original native project changed during edited save");
            const auto persisted = authoredComponent(*instance,outputDir.getChildFile("post-edit-saved.vstpreset"));
            put(receipt,"callbacks_after",(int64)observedProcessCalls.load());
            require(persisted==edited && observedProcessCalls.load()==count && observedProcessFrames.load()==frames,
                    "Native session save changed authored component or performed unexpected processing");
            put(receipt,"native_session_path",editedFile.getFullPathName());
            put(receipt,"status","OBSERVED");
        };
    }
#endif
    editorSmoke (manager.getNodeModelForId (pluginNodeId), *instance, spec, report, outputDir, afterEdit);
    graph.releaseResources(); manager.clear(); graph.clear();
    report.getDynamicObject()->removeProperty ("error");
    put (report, "completion_state", "COMPLETE");
    put (report, "status", "PASS");
}
} // namespace

int main (int argc, char** argv)
{
    const auto casePath = argument (argc, argv, "--mhac-case"), resultPath = argument (argc, argv, "--mhac-output");
    const auto phase = argument (argc, argv, "--mhac-phase");
    if (casePath.isEmpty() || resultPath.isEmpty() || phase.isEmpty())
    {
        std::cerr << "Usage: mhac_element --mhac-case case.json --mhac-output result.json --mhac-phase save|restore\n"; return 2;
    }
    auto report = object(); put (report, "schema_version", 1); put (report, "host", "element");
    put (report, "phase", phase); put (report, "status", "FAIL"); auto checks = object();
    for (const auto* name : { "discovery", "identity", "parameters", "topology", "state", "processing", "editor" })
        put (checks, name, check ("BLOCKED", "Not reached"));
    put (report, "checks", checks); const auto started = Time::getMillisecondCounterHiRes(); int exitCode = 1;
    try
    {
        var spec; const auto parse = JSON::parse (File (casePath).loadFileAsString(), spec); require (parse.wasOk() && spec.isObject(), "Case JSON parse failed");
        put (report, "case_id", field (spec, "case_id")); put (report, "invocation_id", field (spec, "invocation_id"));
        ScopedJuceInitialiser_GUI gui; execute (spec, phase, report, File (resultPath)); exitCode = 0;
    }
    catch (const std::exception& error) { put (report, "error", String (error.what())); std::cerr << error.what() << "\n"; }
    put (report, "elapsed_seconds", (Time::getMillisecondCounterHiRes() - started) / 1000.0);
    const auto result = File (resultPath); result.getParentDirectory().createDirectory();
    if (! result.replaceWithText (JSON::toString (report, true))) return 3;
    return exitCode;
}
