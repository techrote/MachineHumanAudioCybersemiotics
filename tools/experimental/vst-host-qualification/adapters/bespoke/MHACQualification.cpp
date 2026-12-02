// SPDX-License-Identifier: GPL-3.0-or-later
// Opt-in instrumentation: real Bespoke app graph, VSTPlugin and serializers.
#include "MHACQualification.h"
#include "ModularSynth.h"
#include "VSTPlugin.h"
#include "KeyboardDisplay.h"
#include "PatchCableSource.h"
#include "VSTWindow.h"
#include "ClickButton.h"
#include "ofxJSONElement.h"
#include "SynthGlobals.h"
#include "UserPrefs.h"
#include "juce_audio_formats/juce_audio_formats.h"
#include "pluginterfaces/vst/ivstcomponent.h"
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <limits>
#include <stdexcept>
#if defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif
namespace MHACQualification {
namespace {
using juce::var;
var Object() { return var(new juce::DynamicObject()); }
void Put(var& o, const char* k, const var& v) { o.getDynamicObject()->setProperty(k, v); }
var Get(const var& o, const char* k) { return o.getProperty(k, {}); }
std::string Str(const var& o, const char* k) { return Get(o,k).toString().toStdString(); }
void Require(bool c, const std::string& m) { if (!c) throw std::runtime_error(m); }
double CorrectFixtureTimestamp(double time, int offset, int block, int rate, double sampleRateMs, unsigned& steps) {
 if(!std::isfinite(time)||time<0||offset<0||offset>=block||rate<=0||!std::isfinite(sampleRateMs)||sampleRateMs<=0) throw std::runtime_error("invalid fixture timestamp coordinate");
 double stamp=time+offset*1000.0/rate;
 auto raw=[&]{return (stamp-time)*sampleRateMs;};
 unsigned local=0;
 while(raw()<offset&&local<4){stamp=std::nextafter(stamp,std::numeric_limits<double>::infinity());++local;}
 if(!std::isfinite(raw())||raw()<offset||raw()>=double(offset)+1.0) throw std::runtime_error("fixture timestamp cannot represent requested sample offset");
 steps+=local;
 return stamp;
}
struct Context {
 var test, report, checks;
 juce::File result, session, prefs, startupTrace;
 juce::String phase;
 juce::PluginDescription description;
 juce::Array<var> stateSetupOrder;
 VSTPlugin* module = nullptr;
 KeyboardDisplay* keyboard = nullptr;
 double started = 0;
 int stage = 0, ticks = 0;
 std::atomic<bool> done{false}, graphicsRejected{false};
 std::atomic<unsigned> startupEvents{0};
 std::atomic<bool> prepared{false};
};
std::unique_ptr<Context> context;
std::mutex startupTraceMutex;
std::atomic<const char*> lastStartupStage{"qualification_configure"};
#if defined(_WIN32)
HANDLE exceptionTrace = INVALID_HANDLE_VALUE;
volatile LONG exceptionSequence = 0, exceptionWriting = 0;
char exceptionBuffer[16384];
std::size_t AppendModuleAddress(char* text,std::size_t capacity,const void* address) {
 HMODULE module=nullptr;char path[MAX_PATH]{};
 GetModuleHandleExA(GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS|GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,reinterpret_cast<LPCSTR>(address),&module);
 if(module)GetModuleFileNameA(module,path,MAX_PATH-1);
 const char* name=std::strrchr(path,'\\');name=name?name+1:path;
 char safeName[MAX_PATH]{};std::size_t i=0;
 for(;name[i]&&i<MAX_PATH-1;++i){const auto c=(unsigned char)name[i];safeName[i]=(c<32||c>126||c=='"'||c=='\\')?'_':(char)c;}
 const auto offset=module?(std::uintptr_t)address-(std::uintptr_t)module:0;
 const int written=std::snprintf(text,capacity,"{\"address\":\"%p\",\"module\":\"%s\",\"module_base\":\"%p\",\"module_offset\":\"0x%llx\"}",address,safeName,module,(unsigned long long)offset);
 return written>0?std::min((std::size_t)written,capacity-1):0;
}
LONG CALLBACK ObserveWindowsException(EXCEPTION_POINTERS* pointers) {
 if(!pointers||!pointers->ExceptionRecord||exceptionTrace==INVALID_HANDLE_VALUE)return EXCEPTION_CONTINUE_SEARCH;
 const DWORD code=pointers->ExceptionRecord->ExceptionCode;
 if(code!=EXCEPTION_ACCESS_VIOLATION&&code!=EXCEPTION_ILLEGAL_INSTRUCTION&&code!=EXCEPTION_IN_PAGE_ERROR&&code!=EXCEPTION_INT_DIVIDE_BY_ZERO)return EXCEPTION_CONTINUE_SEARCH;
 const LONG sequence=InterlockedIncrement(&exceptionSequence);
 if(sequence>4||InterlockedCompareExchange(&exceptionWriting,1,0)!=0)return EXCEPTION_CONTINUE_SEARCH;
 std::size_t used=(std::size_t)std::snprintf(exceptionBuffer,sizeof(exceptionBuffer),"{\"schema_version\":1,\"observation\":\"first-chance; handling decision unchanged\",\"sequence\":%ld,\"thread_id\":%lu,\"exception_code\":\"0x%08lx\",\"startup_stage\":\"%s\",\"exception_location\":",sequence,GetCurrentThreadId(),code,lastStartupStage.load());
 used+=AppendModuleAddress(exceptionBuffer+used,sizeof(exceptionBuffer)-used,pointers->ExceptionRecord->ExceptionAddress);
 used+=(std::size_t)std::snprintf(exceptionBuffer+used,sizeof(exceptionBuffer)-used,",\"access_kind\":%llu,\"access_address\":\"0x%llx\",\"stack_kind\":\"CaptureStackBackTrace inside observer\",\"stack\":[",(unsigned long long)(pointers->ExceptionRecord->NumberParameters>0?pointers->ExceptionRecord->ExceptionInformation[0]:0),(unsigned long long)(pointers->ExceptionRecord->NumberParameters>1?pointers->ExceptionRecord->ExceptionInformation[1]:0));
 void* frames[24]{};const auto count=CaptureStackBackTrace(0,24,frames,nullptr);
 for(USHORT i=0;i<count&&used+1024<sizeof(exceptionBuffer);++i){if(i)exceptionBuffer[used++]=',';used+=AppendModuleAddress(exceptionBuffer+used,sizeof(exceptionBuffer)-used,frames[i]);}
 used+=(std::size_t)std::snprintf(exceptionBuffer+used,sizeof(exceptionBuffer)-used,"]}\n");DWORD written=0;
 WriteFile(exceptionTrace,exceptionBuffer,(DWORD)used,&written,nullptr);FlushFileBuffers(exceptionTrace);
 InterlockedExchange(&exceptionWriting,0);return EXCEPTION_CONTINUE_SEARCH;
}
void EnableWindowsExceptionTrace() {
 const auto path=context->result.getSiblingFile(context->phase+"-windows-exceptions.jsonl");
 exceptionTrace=CreateFileW(path.getFullPathName().toWideCharPointer(),GENERIC_WRITE,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,CREATE_ALWAYS,FILE_ATTRIBUTE_NORMAL|FILE_FLAG_WRITE_THROUGH,nullptr);
 Require(exceptionTrace!=INVALID_HANDLE_VALUE,"cannot create bounded Windows exception metadata file");
 Require(AddVectoredExceptionHandler(1,ObserveWindowsException)!=nullptr,"cannot install observing Windows exception handler");
 Put(context->report,"windows_exception_trace_path",path.getFullPathName());
}
#endif
bool HasNativeInitialMidiSetup() { return Str(context->test,"state_setup")=="one_silent_processing_block_with_native_initial_midi"; }
bool HasStateSetup() { return Str(context->test,"state_setup")=="one_silent_processing_block"||HasNativeInitialMidiSetup(); }
void StateSetupStage(const char* stage) {
 if(!HasStateSetup())return;
 context->stateSetupOrder.add(stage);
 auto setup=Get(context->report,"state_setup");if(!setup.isObject())setup=Object();
 Put(setup,"mode",Get(context->test,"state_setup"));Put(setup,"order",context->stateSetupOrder);Put(context->report,"state_setup",setup);
}
void Check(const char* name, const char* status, const juce::String& detail) {
 var item = Object(); Put(item,"status",status); Put(item,"detail",detail); Put(context->checks,name,item);
}
void Persist() {
 Put(context->report,"checks",context->checks);
 context->result.getParentDirectory().createDirectory();
 Require(context->result.replaceWithText(juce::JSON::toString(context->report,false)),"cannot write result");
}
void Finish(const char* status, const juce::String& detail = {}) {
 if (context->done.exchange(true)) return;
 Put(context->report,"status",status);
 if (detail.isNotEmpty()) { Put(context->report,"detail",detail); Put(context->report,"error",detail); }
 Persist();
 juce::JUCEApplication::getInstance()->setApplicationReturnValue(juce::String(status)=="PASS" ? 0 : 2);
 juce::JUCEApplication::quit();
}
struct StartupWatchdog : juce::Timer {
 void timerCallback() override {
  if(!context||context->done){stopTimer();return;}
  if(!context->prepared.load()&&juce::Time::getMillisecondCounterHiRes()-context->started>30000){
   stopTimer();Finish("BLOCKED","Bespoke graphics/resource initialization did not complete within 30 seconds; a working OpenGL 3.2 context is required");
  }
 }
};
std::unique_ptr<StartupWatchdog> startupWatchdog;
struct VSTIdentity : juce::ExtensionsVisitor {
 juce::String processor, controller;
 void visitVST3Client(const VST3Client& client) override {
  auto preset=client.getPreset();
  if (preset.getSize()>=40 && std::memcmp(preset.getData(),"VST3",4)==0)
   processor=juce::String::fromUTF8(static_cast<const char*>(preset.getData())+8,32).toUpperCase();
  Steinberg::TUID cid{};
  if (client.getIComponentPtr() && client.getIComponentPtr()->getControllerClassId(cid)==Steinberg::kResultOk) {
   Steinberg::FUID uid(cid); char text[33]{}; uid.toString(text); controller=text;
  }
 }
};
juce::AudioPluginInstance& Instance() {
 auto* p=dynamic_cast<juce::AudioPluginInstance*>(context->module->GetAudioProcessor());
 Require(p!=nullptr,"VSTPlugin has no real AudioPluginInstance"); return *p;
}
juce::AudioProcessorParameter* Parameter(juce::AudioProcessor& p,const juce::String& id) {
 for(auto* v:p.getParameters()) if(auto* h=dynamic_cast<juce::HostedAudioProcessorParameter*>(v)) if(h->getParameterID()==id) return v;
 return nullptr;
}
void CaptureIdentity() {
 auto& instance=Instance(); auto desc=instance.getPluginDescription();
 Require(desc.pluginFormatName=="VST3","loaded instance is not VST3");
 // JUCE Windows may report the exact inner library; retain the raw observation.
 Put(context->report,"loaded_module_path",desc.fileOrIdentifier);
 Require(juce::File::isAbsolutePath(desc.fileOrIdentifier),"loaded module path is not absolute");
 const auto bundle=juce::File(Get(context->test,"module_path").toString()).getLinkedTarget();
 const auto relative=Get(context->test,"module_binary").toString();
 Require(relative.isNotEmpty()&&!juce::File::isAbsolutePath(relative),"declared module binary must be relative");
 for(const auto& part:juce::StringArray::fromTokens(relative.replaceCharacter('\\','/'),"/",""))
  Require(part.isNotEmpty()&&part!="."&&part!=".."&&!part.containsChar(':'),"unsafe declared module binary path");
 const auto binary=bundle.getChildFile(relative).getLinkedTarget();
 Require(binary.isAChildOf(bundle)&&binary.existsAsFile(),"declared extracted module binary missing or outside bundle");
 const auto loaded=juce::File(desc.fileOrIdentifier).getLinkedTarget();
 Require(loaded==bundle||loaded==binary,"loaded module path differs from exact bundle or declared binary");
 Put(context->report,"loaded_path_kind",loaded==bundle?"bundle":"declared_binary");
 Put(context->report,"declared_module_binary_path",binary.getFullPathName());
 VSTIdentity id; instance.getExtensions(id);
 auto expected=Get(context->test,"plugin"); var plugin=Object();
 Put(plugin,"name",desc.name); Put(plugin,"class_id",id.processor); Put(plugin,"controller_id",id.controller.toUpperCase());
 Put(plugin,"type",desc.isInstrument?"instrument":"effect"); Put(plugin,"juce_unique_id",juce::String::toHexString(desc.uniqueId)); Put(plugin,"category",desc.category);
 Put(plugin,"input_channels",instance.getTotalNumInputChannels()); Put(plugin,"output_channels",instance.getTotalNumOutputChannels());
 juce::Array<var> parameters;
 for(auto* v:instance.getParameters()) {
  auto* h=dynamic_cast<juce::HostedAudioProcessorParameter*>(v); Require(h!=nullptr,"parameter without hosted identity");
  var p=Object(); Put(p,"id",h->getParameterID()); Put(p,"name",v->getName(512)); Put(p,"value",v->getValue()); parameters.add(p);
 }
 Put(plugin,"parameters",parameters); Put(context->report,"plugin",plugin);
 Require(id.processor.length()==32,"runtime processor CID unavailable");
 Require(id.processor.equalsIgnoreCase(Get(expected,"class_id").toString()),"runtime processor CID mismatch");
 Require(id.controller.equalsIgnoreCase(Get(expected,"controller_id").toString()),"runtime controller CID mismatch");
 Require(desc.name==Get(expected,"name").toString(),"plugin name mismatch");
 Require((desc.isInstrument?"instrument":"effect")==Str(expected,"type"),"instrument/effect category mismatch");
 auto channels=Get(context->test,"channels");
 Require(instance.getTotalNumInputChannels()==(int)Get(channels,"input"),"plugin input channel mismatch");
 Require(instance.getTotalNumOutputChannels()==(int)Get(channels,"output"),"plugin output channel mismatch");
 auto params=Get(expected,"parameters");
 Require(params.isArray() && params.size()==parameters.size(),"plugin parameter count mismatch");
 for(int i=0;i<params.size();++i) {
  const auto& p=params[i];const auto& actual=parameters[i];
  Require(Get(actual,"id")==Get(p,"id")&&Get(actual,"name")==Get(p,"name"),"parameter identity/order mismatch: "+Str(p,"id"));
 }
 Check("identity","PASS","Runtime VST3 processor/controller CIDs, path, category, channels and all parameter identities verified");
}
void ScanAndLoad(ModularSynth& synth) {
 auto& formats=synth.GetAudioPluginFormatManager(); juce::AudioPluginFormat* vst3=nullptr;
 for(int i=0;i<formats.getNumFormats();++i) if(formats.getFormat(i)->getName()=="VST3") vst3=formats.getFormat(i);
 Require(vst3!=nullptr,"host build has no VST3 format");
 juce::File module(Get(context->test,"module_path").toString());
 Require(module.exists() && module.getFileExtension()==".vst3","missing or non-VST3 distribution bundle");
 auto& known=synth.GetKnownPluginList(); known.clear();
 // The parent process bounds this explicit-file in-process application scan.
 juce::OwnedArray<juce::PluginDescription> found; known.scanAndAddFile(module.getFullPathName(),true,found,*vst3);
 Require(found.size()>0,"host scan found no plugin classes"); int matches=0;
 for(auto* d:found) if(d->name==Get(Get(context->test,"plugin"),"name").toString()) {context->description=*d;++matches;}
 Require(matches==1,"scan must find one named class; actual CID is checked after loading");
 if(auto xml=known.createXml()) Require(xml->writeTo(juce::File(ofToDataPath("vst/found_vsts.xml"))),"cannot save isolated scan database");
 Check("discovery","PASS","Bespoke KnownPluginList/format manager scanned the exact extracted distribution bundle");
 if(context->phase=="restore") {
  Require(context->session.existsAsFile(),"native .bsk missing"); synth.LoadState(context->session.getFullPathName().toStdString());
  StateSetupStage("native_session_loaded");
 } else {
  ofxJSONElement patch; patch["modules"]=Json::Value(Json::arrayValue);
  ofxJSONElement output; output["type"]="output"; output["name"]="mhac_output"; output["position"][0]=650; output["position"][1]=180; output["channels"]=2; output["limit"]=0; patch["modules"].append(output);
  ofxJSONElement plugin; plugin["type"]="vstplugin"; plugin["name"]="mhac_plugin"; plugin["position"][0]=320; plugin["position"][1]=180;
  plugin["pluginId"]=context->description.createIdentifierString().toStdString(); plugin["target"]="mhac_output"; plugin["parameterversion"]=1; patch["modules"].append(plugin);
  if(context->description.isInstrument) {
   ofxJSONElement keyboard;keyboard["type"]="keyboarddisplay";keyboard["name"]="mhac_keyboard";keyboard["position"][0]=80;keyboard["position"][1]=410;keyboard["target"]="mhac_plugin";keyboard["latch"]=false;keyboard["allow_hover_typing_input"]=true;patch["modules"].append(keyboard);
  }
  if(!context->description.isInstrument) {
   ofxJSONElement input; input["type"]="input"; input["name"]="mhac_input"; input["position"][0]=80; input["position"][1]=180; input["channels"]=2; input["target"]="mhac_plugin"; patch["modules"].append(input);
  }
  synth.LoadLayout(patch);
 }
 context->module=dynamic_cast<VSTPlugin*>(synth.FindModule("mhac_plugin"));
 Require(context->module!=nullptr,"native patch did not reconstruct VSTPlugin");
 if(context->description.isInstrument){context->keyboard=dynamic_cast<KeyboardDisplay*>(synth.FindModule("mhac_keyboard"));Require(context->keyboard!=nullptr,"native instrument patch did not reconstruct KeyboardDisplay");}
 context->stage=1;
}
void SetHostParameter(const juce::String& id, float target) {
 auto& instance=Instance();auto* parameter=Parameter(instance,id);
 Require(parameter!=nullptr,"requested parameter absent");
 Require(std::isfinite(target)&&target>=0&&target<=1,"invalid normalized parameter");
 auto controlName="paramid_"+id.toStdString();context->module->OnUIControlRequested(controlName.c_str());
 auto* control=context->module->FindUIControl(controlName.c_str(),false);Require(control!=nullptr,"Bespoke parameter slider absent");
 parameter->beginChangeGesture();control->SetValue(target,gTime,true);parameter->endChangeGesture();
 Require(std::abs(parameter->getValue()-target)<=1e-6f,"native parameter slider did not apply requested value");
}
void PutInputMidiObservation(var& target,bool includeFrame) {
 const auto* module=context->module;const auto* events=module->MHACInputMidiMessages();
 const auto count=module->MHACCapturedInputMidiCount();juce::Array<var> messages;
 for(int i=0;i<count;++i) {
  const auto& event=events[i];var item=Object();juce::Array<var> bytes;
  for(int byte=0;byte<event.byteCount&&byte<VSTPlugin::kMHACMidiByteCapacity;++byte)bytes.add((int)event.bytes[byte]);
  Put(item,"sample_offset",event.sampleOffset);Put(item,"bytes",bytes);
  if(includeFrame)Put(item,"frame",(juce::int64)event.frame+event.sampleOffset);
  messages.add(item);
 }
 Put(target,"native_input_midi_messages",messages);
 Put(target,"native_input_midi_total_count",(juce::int64)module->MHACObservedInputMidiCount());
 Put(target,"native_input_midi_captured_count",count);
 Put(target,"native_input_midi_overflow",module->MHACInputMidiOverflow());
 Put(target,"native_input_midi_capture_capacity",VSTPlugin::kMHACMidiEventCapacity);
 Put(target,"native_input_midi_byte_capacity",VSTPlugin::kMHACMidiByteCapacity);
}
void RequireCompleteInputMidiObservation(std::uint64_t completedMidiEvents) {
 Require(!context->module->MHACInputMidiOverflow(),"native input MIDI observation exceeded the bounded capture");
 Require(context->module->MHACObservedInputMidiCount()==completedMidiEvents&&
         (std::uint64_t)context->module->MHACCapturedInputMidiCount()==completedMidiEvents,
         "native input MIDI observation/completed callback count mismatch");
 const auto* events=context->module->MHACInputMidiMessages();const int block=(int)Get(context->test,"block_size");
 for(int i=0;i<context->module->MHACCapturedInputMidiCount();++i)
  Require(events[i].sampleOffset>=0&&events[i].sampleOffset<block,"native input MIDI offset outside actual block");
}
void RequireDeclaredSetupMidi(const var& setup) {
 auto actual=Get(setup,"native_input_midi_messages");
 auto expected=Get(Get(context->test,"state_setup_midi_by_host"),"bespoke");
 Require(actual.isArray()&&expected.isArray()&&actual.size()==expected.size(),
         "declared native initial MIDI message count mismatch");
 for(int i=0;i<actual.size();++i) {
  Require(Get(actual[i],"sample_offset")==Get(expected[i],"sample_offset"),
          "declared native initial MIDI sample offset mismatch");
  const auto a=Get(actual[i],"bytes"),e=Get(expected[i],"bytes");
  Require(a.isArray()&&e.isArray()&&a.size()==e.size(),"declared native initial MIDI byte count mismatch");
  for(int j=0;j<a.size();++j)Require(a[j]==e[j],"declared native initial MIDI bytes/order mismatch");
 }
}
void RunDeclaredStateSetup(ModularSynth& synth) {
 if(!HasStateSetup())return;
 // This is a separately declared active-save case. The stopped path never calls it.
 // Restore parameters have already been observed, without reapplication or processing.
 CaptureIdentity();auto setup=Get(context->report,"state_setup");
 Put(setup,"timing",context->phase=="save"?"before_native_save":"after_native_restore_and_parameter_verification");
 Put(setup,"parameters_before",Get(Get(context->report,"plugin"),"parameters"));
 const auto callsBefore=context->module->MHACProcessCalls();const auto framesBefore=context->module->MHACProcessedFrames();const auto midiBefore=context->module->MHACInputMidiEvents();
 Put(setup,"native_process_calls_before",(juce::int64)callsBefore);Put(context->report,"state_setup",setup);
 Require(callsBefore==0&&framesBefore==0&&midiBefore==0,"declared state setup requires zero preceding native plugin callbacks or MIDI input");
 context->module->MHACBeginInputMidiObservation();
 const int block=(int)Get(context->test,"block_size"),rate=(int)Get(context->test,"sample_rate");
 juce::AudioBuffer<float> input(2,block),output(2,block);input.clear();output.clear();
 Put(setup,"input_peak",input.getMagnitude(0,block));Put(setup,"stimulus_parameter_event_count",0);
 gTime=0;if(context->keyboard)context->keyboard->SetEnabled(false);synth.SetAudioPaused(false);
 synth.AudioIn(input.getArrayOfReadPointers(),block,2);synth.AudioOut(output.getArrayOfWritePointers(),block,2);
 synth.SetAudioPaused(true);if(context->keyboard)context->keyboard->SetEnabled(true);
 const auto callsAfter=context->module->MHACProcessCalls(),framesAfter=context->module->MHACProcessedFrames();
 Put(setup,"native_process_calls_after",(juce::int64)callsAfter);
 const auto midiAfter=context->module->MHACInputMidiEvents();Put(setup,"midi_event_count",(juce::int64)(midiAfter-midiBefore));
 Put(setup,"native_input_midi_events_before",(juce::int64)midiBefore);Put(setup,"native_input_midi_events_after",(juce::int64)midiAfter);
 PutInputMidiObservation(setup,false);
 double energy=0,peak=0;bool finite=true;
 for(int ch=0;ch<2;++ch)for(int n=0;n<block;++n){const double v=output.getSample(ch,n);finite=finite&&std::isfinite(v);if(std::isfinite(v)){energy+=v*v;peak=std::max(peak,std::abs(v));}}
 const auto wavPath=context->result.getSiblingFile(context->phase+"-state-setup.wav");wavPath.deleteFile();
 juce::WavAudioFormat wav;auto stream=wavPath.createOutputStream();Require(stream!=nullptr,"cannot create declared state-setup WAV");
 std::unique_ptr<juce::AudioFormatWriter> writer(wav.createWriterFor(stream.release(),rate,2,32,{},0));
 Require(writer&&writer->writeFromAudioSampleBuffer(output,0,block),"cannot encode declared state-setup audio");writer.reset();
 var audio=Object();Put(audio,"frames",block);Put(audio,"channels",2);Put(audio,"sample_rate",rate);Put(audio,"finite",finite);
 Put(audio,"rms",std::sqrt(energy/(block*2.0)));Put(audio,"peak",peak);Put(audio,"wav_path",wavPath.getFullPathName());
 Put(audio,"native_process_calls",(juce::int64)(callsAfter-callsBefore));Put(audio,"native_processed_frames",(juce::int64)(framesAfter-framesBefore));
 Put(setup,"audio",audio);Put(context->report,"state_setup",setup);StateSetupStage("silent_native_callback");Persist();
 Require(callsAfter-callsBefore==1&&framesAfter-framesBefore==(std::uint64_t)block,"declared state-setup callback/frame count mismatch");
 Require(finite,"declared state-setup audio contains non-finite values");
 RequireCompleteInputMidiObservation(midiAfter-midiBefore);
 if(HasNativeInitialMidiSetup())RequireDeclaredSetupMidi(setup);
 else Require(midiAfter==midiBefore,"declared silent state setup received native MIDI input");
}
void PrepareParametersAndState(ModularSynth& synth) {
 CaptureIdentity(); auto& instance=Instance(); auto values=Get(context->test,"parameters");
 if(values.isArray()) for(const auto& v:*values.getArray()) {
  auto* p=Parameter(instance,Get(v,"id").toString()); Require(p!=nullptr,"requested parameter absent");
  float target=(float)(double)Get(v,"value"); Require(std::isfinite(target)&&target>=0&&target<=1,"invalid normalized value");
  if(context->phase=="save") SetHostParameter(Get(v,"id").toString(),target);
  Require(std::abs(p->getValue()-target)<=1e-6f,"parameter value not restored/accepted: "+Str(v,"id"));
 }
 Check("parameters","PASS",context->phase=="save"?(HasStateSetup()?"Native parameter-slider values verified before the explicitly declared silent callback":"Stopped-host Bespoke parameter-slider gestures accepted before native save"):"Native project restored parameter values before rendering or reassignment");
 StateSetupStage(context->phase=="save"?"initial_parameters_verified":"restored_parameters_verified");RunDeclaredStateSetup(synth);
 if(context->phase=="save") {
  synth.MHACSaveQualificationState(context->session.getFullPathName().toStdString()); Require(context->session.getSize()>32,"native .bsk serializer produced no project");
  StateSetupStage("native_session_saved");
 }
 Check("state","PASS",context->phase=="save"?(HasStateSetup()?"Native .bsk saved through ModularSynth/ModuleContainer/VSTPlugin after the declared silent callback":"Native .bsk saved through ModularSynth/ModuleContainer/VSTPlugin before processing"):"Fresh application used native LoadState and VSTPlugin pending-state restoration");
 auto layout=synth.GetLayout(); auto layoutPath=context->result.getSiblingFile(context->phase+"-native-layout.json");
 Require(layoutPath.replaceWithText(layout.getRawString(true)),"cannot retain layout witness"); juce::Array<var> topology;
 for(const auto& m:layout["modules"]) {
  Require(m["name"].asString().rfind("mhac_",0)==0,"unexpected saved module in native patch");
  var t=Object(); Put(t,"name",juce::String(m["name"].asString()));Put(t,"type",juce::String(m["type"].asString()));Put(t,"target",juce::String(m.get("target","").asString()));topology.add(t);
 }
 Require(topology.size()==3,"unexpected native serializable module count");
 Require(layout["ui_modules"].size()==0,"unexpected serializable module in native UI layer");
 Require(synth.FindModule("mhac_output")!=nullptr,"native output missing");
 auto* target=dynamic_cast<IDrawableModule*>(context->module->GetTarget());
 Require(target && std::string(target->Name())=="mhac_output","plugin output routing was not reconstructed");
 if(!context->description.isInstrument) {
  auto* input=dynamic_cast<IAudioSource*>(synth.FindModule("mhac_input"));
  Require(input && input->GetTarget()==dynamic_cast<IAudioReceiver*>(context->module),"effect input routing was not reconstructed");
 }
 if(context->keyboard){
  auto* cable=context->keyboard->GetPatchCableSource();Require(cable!=nullptr,"native keyboard note cable missing");
  const auto& receivers=cable->GetNoteReceivers();
  Require(receivers.size()==1&&receivers[0]==dynamic_cast<INoteReceiver*>(context->module),"native keyboard cable does not target the exact VSTPlugin receiver");
  Require(context->keyboard->IsEnabled(),"saved audition keyboard is disabled");
  var midi=Object();Put(midi,"source","mhac_keyboard");Put(midi,"destination","mhac_plugin");Put(midi,"receiver_count",(int)receivers.size());
  Put(midi,"path","KeyboardDisplay inherited INoteSource::PlayNoteOutput(scheduled) -> NoteOutput -> native patch cable -> VSTPlugin");
  Put(midi,"physical_key_click_exercised",false);Put(context->report,"midi_routing",midi);
 }
 std::vector<IDrawableModule*> allModules;synth.GetAllModules(allModules);
 std::sort(allModules.begin(),allModules.end(),[](auto* a,auto* b){return std::string(a->Name())<std::string(b->Name());});
 juce::Array<var> inventory;for(auto* item:allModules){var m=Object();Put(m,"name",juce::String(item->Name()));Put(m,"type",juce::String(item->GetTypeName()));Put(m,"saveable",item->IsSaveable());inventory.add(m);}
 var graph=Object();Put(graph,"modules",topology);Put(graph,"application_root_modules",inventory);Put(graph,"application_root_module_count",(int)allModules.size());Put(graph,"ui_serializable_module_count",(int)layout["ui_modules"].size());
 Put(context->report,"topology",graph);Put(context->report,"native_layout_path",layoutPath.getFullPathName());
 Check("topology","PASS","Native audio graph and instrument keyboard note-cable receiver identities inspected");CaptureIdentity();
 context->stage=3;
}
void BeginEditorWitness() {
 // State/audio observations must precede UI mutations in both fresh processes.
 if(!(bool)Get(context->test,"exercise_editor")){Check("editor","SKIP","Case did not request editor interaction");Finish("PASS");return;}
 auto* open=dynamic_cast<ClickButton*>(context->module->FindUIControl("open",false));Require(open!=nullptr,"Bespoke editor-open control absent");
 context->module->ButtonClicked(open,gTime);context->module->Poll();context->stage=2;context->ticks=0;
}
juce::Slider* FindSlider(juce::Component* component) {
 if(auto* slider=dynamic_cast<juce::Slider*>(component))return slider;
 for(auto* child:component->getChildren())if(auto* slider=FindSlider(child))return slider;
 return nullptr;
}
juce::Slider* FindNamedSlider(juce::Component* component,const juce::String& name) {
 if(auto* label=dynamic_cast<juce::Label*>(component))
  if(label->getText()==name)if(auto* slider=FindSlider(label->getParentComponent()))return slider;
 for(auto* child:component->getChildren())if(auto* slider=FindNamedSlider(child,name))return slider;
 return nullptr;
}
void EditorWitness() {
 juce::AudioProcessorEditor* editor=nullptr;VSTWindow* window=nullptr;
 auto& desktop=juce::Desktop::getInstance();
 for(int i=0;i<desktop.getNumComponents();++i)if(auto* w=dynamic_cast<VSTWindow*>(desktop.getComponent(i)))
  if(auto* e=dynamic_cast<juce::AudioProcessorEditor*>(w->getContentComponent()))if(&e->processor==&Instance()){editor=e;window=w;break;}
 if(!editor||!window||!editor->isShowing()){Check("editor","BLOCKED","Editor did not become visible in real Bespoke VSTWindow");return;}
 Require(editor->getWidth()>0&&editor->getHeight()>0,"editor size invalid");window->toFront(true);editor->setSize(editor->getWidth(),editor->getHeight());editor->repaint();
 bool generic=dynamic_cast<juce::GenericAudioProcessorEditor*>(editor)!=nullptr;
 var witness=Object();Put(witness,"width",editor->getWidth());Put(witness,"height",editor->getHeight());Put(witness,"kind",generic?"host-generic":"plugin-custom");
 if(generic){
  Check("plugin_custom_editor","SKIP","Plugin has no custom view; Bespoke's real generic editor is separately exercised");
  bool changed=false;
  for(auto* parameter:Instance().getParameters()){
   if(!parameter->isAutomatable()||parameter->isBoolean()||parameter->getNumSteps()<=2||!parameter->getAllValueStrings().isEmpty())continue;
   auto* hosted=dynamic_cast<juce::HostedAudioProcessorParameter*>(parameter);if(!hosted)continue;
   auto* slider=FindNamedSlider(editor,parameter->getName(128));if(!slider)continue;
   float before=parameter->getValue();double desired=before<0.5?0.75:0.25;
   slider->setValue(desired,juce::sendNotificationSync);float after=parameter->getValue();
   Require(std::abs(after-before)>1e-6f&&std::abs(after-(float)slider->getValue())<=1e-6f,"generic editor control did not reach actual plugin parameter");
   slider->setValue(before,juce::sendNotificationSync);Require(std::abs(parameter->getValue()-before)<=1e-6f,"generic editor did not restore original parameter");
   Put(witness,"parameter_id",hosted->getParameterID());Put(witness,"value_before",before);Put(witness,"value_changed",after);Put(witness,"value_restored",parameter->getValue());changed=true;break;
  }
  Put(context->report,"editor_witness",witness);
  Check("editor",changed?"PASS":"BLOCKED",changed?"Actual Bespoke generic editor control changed and restored an observed plugin parameter":"Generic editor exists but no automatable slider witness was available");
 }else{
  Require(Instance().hasEditor()&&Instance().getActiveEditor()==editor,"custom editor identity mismatch");
  Put(witness,"custom_wrapper_visible",true);
  Put(witness,"native_attachment_observed",false);
  Put(witness,"authored_control_interaction_observed",false);
  Put(witness,"observation_scope","Bespoke VSTWindow and JUCE wrapper lifecycle only");
  Check("plugin_custom_editor","BLOCKED","Pinned JUCE7 does not expose IPlugView::attached result; visible wrapper alone does not establish native view attachment");Put(context->report,"editor_witness",witness);
  Check("editor","BLOCKED","Bespoke custom-editor wrapper opened with focus/size/repaint; native attachment and authored-control interaction remain unobserved");
 }
 juce::Component::SafePointer<juce::AudioProcessorEditor> savedEditor(editor);
 juce::Component::SafePointer<VSTWindow> savedWindow(window);window->closeButtonPressed();
 Require(savedEditor==nullptr&&savedWindow==nullptr,"native editor window did not destroy its owned editor");
 Put(witness,"closed_through_native_window",true);
}

void Render(ModularSynth& synth) {
 int frames=(int)Get(context->test,"frame_count"),block=(int)Get(context->test,"block_size"),rate=(int)Get(context->test,"sample_rate");
 juce::AudioBuffer<float> input(2,block),output(2,block),render(2,frames);input.clear();output.clear();render.clear();
 auto signal=Get(context->test,"input_signal");auto signalType=Str(signal,"type");
 double amplitude=(double)Get(signal,"amplitude"),frequency=(double)Get(signal,"frequency");
 std::uint32_t rng=(std::uint32_t)(int)Get(signal,"seed");if(rng==0)rng=1;
 auto stimuli=Get(context->test,"stimuli");juce::Array<var> automation;double energy=0,peak=0;bool finite=true;
 Require(context->module->IsEnabled(),"native VSTPlugin is bypassed");
 auto callsBefore=context->module->MHACProcessCalls();auto framesBefore=context->module->MHACProcessedFrames();
 const auto midiBefore=context->module->MHACInputMidiEvents();
 Put(context->report,"pre_primary_native_process_calls",(juce::int64)callsBefore);
 Put(context->report,"pre_primary_native_processed_frames",(juce::int64)framesBefore);
 Put(context->report,"pre_primary_native_input_midi_events",(juce::int64)midiBefore);
 Require(callsBefore==(HasStateSetup()?1u:0u)&&framesBefore==(HasStateSetup()?(std::uint64_t)block:0u),
         "unexpected native callbacks before primary rendering");
 context->module->MHACBeginInputMidiObservation();
 if(context->keyboard)context->keyboard->SetEnabled(false);
 const auto timestampMode=juce::SystemStats::getEnvironmentVariable("MHAC_BESPOKE_FIXTURE_TIMESTAMP",{});
 Require(timestampMode.isEmpty()||timestampMode=="1","invalid fixture timestamp diagnostic flag");
 const bool correctTimestamp=timestampMode=="1";
 const auto timestampCase=Str(context->test,"case_id");
 Require(!correctTimestamp||(timestampCase=="m5-logos-windows-x64-core-48k-256"||timestampCase=="m5-logos-linux-x86_64-core-48k-256"||timestampCase=="m5-articulum-windows-x64-core-48k-256"||timestampCase=="m5-articulum-linux-x86_64-core-48k-256"||timestampCase=="m5-polyphoneme-windows-x64-core-48k-256"||timestampCase=="m5-polyphoneme-linux-x86_64-core-48k-256"||timestampCase=="m5-semantic-voices-windows-x64-core-48k-256"||timestampCase=="m5-semantic-voices-linux-x86_64-core-48k-256"),"timestamp correction limited to the eight pinned M5 diagnostics");
 unsigned timestampSteps=0;
 int dispatchedNotes=0,dispatchedCC=0;gTime=0;synth.SetAudioPaused(false);
 for(int frame=0;frame<frames;frame+=block) {
  input.clear();output.clear();
  for(int n=0;n<block;++n) {
   float v=0;
   if(signalType=="sine")v=(float)(amplitude*std::sin(2*juce::MathConstants<double>::pi*frequency*(frame+n)/rate));
   else if(signalType=="impulse")v=frame+n==0?(float)amplitude:0;
   else if(signalType=="noise"){rng^=rng<<13;rng^=rng>>17;rng^=rng<<5;v=(float)(amplitude*((double)rng/2147483648.0-1.0));}
   input.setSample(0,n,v);input.setSample(1,n,v);
  }
  if(stimuli.isArray())for(const auto& event:*stimuli.getArray()) {
   int f=(int)Get(event,"frame");if(f<frame||f>=frame+block)continue;auto type=Str(event,"type");
   if(type=="parameter") {
    SetHostParameter(Get(event,"id").toString(),(float)(double)Get(event,"value"));
    var witness=Object();Put(witness,"frame",f);Put(witness,"id",Get(event,"id"));Put(witness,"value",Parameter(Instance(),Get(event,"id").toString())->getValue());automation.add(witness);
   } else if(type=="note_on"||type=="note_off") {
    int velocity=type=="note_off"?0:juce::roundToInt(127*(double)Get(event,"velocity"));
    const double timestamp=correctTimestamp?CorrectFixtureTimestamp(gTime,f-frame,block,rate,gSampleRateMs,timestampSteps):gTime+(f-frame)*1000.0/rate;
    NoteMessage note(timestamp,(int)Get(event,"note"),velocity);
    if(context->keyboard)context->keyboard->PlayNoteOutput(note,true);else context->module->PlayNote(note);++dispatchedNotes;
   } else if(type=="cc"){
    if(context->keyboard)context->keyboard->SendCC((int)Get(event,"controller"),(int)Get(event,"value"),(int)Get(event,"channel")-1);else context->module->SendCC((int)Get(event,"controller"),(int)Get(event,"value"),(int)Get(event,"channel")-1);++dispatchedCC;
   }
  }
  synth.AudioIn(input.getArrayOfReadPointers(),block,2);synth.AudioOut(output.getArrayOfWritePointers(),block,2);
  for(int ch=0;ch<2;++ch) {
   render.copyFrom(ch,frame,output,ch,0,block);
   for(int n=0;n<block;++n){double v=output.getSample(ch,n);finite=finite&&std::isfinite(v);if(std::isfinite(v)){energy+=v*v;peak=std::max(peak,std::abs(v));}}
  }
 }
 synth.SetAudioPaused(true);if(context->keyboard)context->keyboard->SetEnabled(true);
 auto processCalls=context->module->MHACProcessCalls()-callsBefore;auto processedFrames=context->module->MHACProcessedFrames()-framesBefore;
 const auto midiAfter=context->module->MHACInputMidiEvents();
 Require(processCalls==(std::uint64_t)(frames/block)&&processedFrames==(std::uint64_t)frames,"native VSTPlugin processBlock callback/frame count mismatch");
 auto midi=Get(context->report,"midi_routing");if(midi.isObject()){Put(midi,"fixture_note_events_dispatched",dispatchedNotes);Put(midi,"fixture_cc_events_dispatched",dispatchedCC);Put(midi,"keyboard_ui_enabled_during_render",false);}
 auto wavPath=context->result.getSiblingFile(context->phase+"-audio.wav");wavPath.deleteFile();
 juce::WavAudioFormat wav;auto stream=wavPath.createOutputStream();Require(stream!=nullptr,"cannot create WAV");
 std::unique_ptr<juce::AudioFormatWriter> writer(wav.createWriterFor(stream.release(),rate,2,32,{},0));
 Require(writer&&writer->writeFromAudioSampleBuffer(render,0,frames),"cannot encode audio witness");writer.reset();
 double rms=std::sqrt(energy/(frames*2.0));var audio=Object();Put(audio,"frames",frames);Put(audio,"channels",2);Put(audio,"sample_rate",rate);
 Put(audio,"process_calls",(juce::int64)processCalls);Put(audio,"native_process_calls",(juce::int64)processCalls);Put(audio,"native_processed_frames",(juce::int64)processedFrames);Put(audio,"noise_algorithm","xorshift32:13,17,5;zero-seed=1");Put(audio,"finite",finite);Put(audio,"rms",rms);Put(audio,"peak",peak);Put(audio,"wav_path",wavPath.getFullPathName());
 Put(audio,"native_input_midi_events_before",(juce::int64)midiBefore);Put(audio,"native_input_midi_events_after",(juce::int64)midiAfter);
 PutInputMidiObservation(audio,true);
 Put(audio,"fixture_timestamp_correction",correctTimestamp);
 Put(audio,"fixture_timestamp_ulp_steps",(int)timestampSteps);
 Put(context->report,"audio",audio);Persist();
 RequireCompleteInputMidiObservation(midiAfter-midiBefore);
 auto expected=Get(context->test,"expected");Require(finite,"audio contains non-finite values");Require(peak<=(double)Get(expected,"peak_max"),"audio peak exceeds case-specific bound");
 if(!Get(expected,"rms_min").isVoid())Require(rms>=(double)Get(expected,"rms_min"),"audio RMS below case-specific lower bound");
 Check("processing","PASS","Deterministic stimuli traversed ModularSynth AudioIn/AudioOut, native patch routing and VSTPlugin::Process");
 StateSetupStage("primary_render");
 auto before=Get(context->report,"plugin");CaptureIdentity();Put(context->report,"post_render_plugin",Get(context->report,"plugin"));Put(context->report,"plugin",before);Put(context->report,"parameter_observation_phase","before_render");Put(context->report,"automation",automation);context->stage=4;Persist();
}
}
bool Configure(const juce::StringArray& args) {
 int index=args.indexOf("--mhac-case");if(index<0)return true;context=std::make_unique<Context>();
 try {
  Require(index+1<args.size(),"--mhac-case needs path");int output=args.indexOf("--mhac-output"),phase=args.indexOf("--mhac-phase");
  Require(output>=0&&output+1<args.size()&&phase>=0&&phase+1<args.size(),"requires --mhac-output and --mhac-phase");
  context->result=juce::File(args[output+1]);
      const auto isolation=juce::SystemStats::getEnvironmentVariable("MHAC_QUALIFICATION_ROOT",{});
      const auto dataRoot=juce::SystemStats::getEnvironmentVariable("BESPOKE_DATA_DIR",{});
      Require(juce::File::isAbsolutePath(isolation)&&juce::File::isAbsolutePath(dataRoot),"absolute isolated MHAC_QUALIFICATION_ROOT and BESPOKE_DATA_DIR required");
      Require(juce::File(dataRoot).isAChildOf(juce::File(isolation)),"BESPOKE_DATA_DIR must be within the isolated qualification root");
      context->phase=args[phase+1];Require(context->phase=="save"||context->phase=="restore","phase must be save or restore");
  auto parse=juce::JSON::parse(juce::File(args[index+1]).loadFileAsString(),context->test);Require(parse.wasOk()&&context->test.isObject(),"invalid case JSON");
  Require((int)Get(context->test,"schema_version")==1,"unsupported case schema");
  Require(Get(context->test,"state_setup").isVoid()||HasStateSetup(),"unsupported declared state setup");
  int frames=(int)Get(context->test,"frame_count"),block=(int)Get(context->test,"block_size"),rate=(int)Get(context->test,"sample_rate");
  Require(rate>=8000&&rate<=192000,"unsupported sample rate");
  Require(block>=16&&block<=4096&&frames>0&&frames<=rate*120&&frames%block==0,"unbounded/unsupported frame or block count");
  if(HasNativeInitialMidiSetup()) {
   const auto map=Get(context->test,"state_setup_midi_by_host");const auto expected=Get(map,"bespoke");
   Require(map.isObject()&&expected.isArray()&&expected.size()<=VSTPlugin::kMHACMidiEventCapacity,
           "explicit bounded Bespoke initial MIDI sequence required");
   for(const auto& message:*expected.getArray()) {
    const auto offset=Get(message,"sample_offset"),bytes=Get(message,"bytes");
    Require(message.isObject()&&message.getDynamicObject()->getProperties().size()==2&&
            (offset.isInt()||offset.isInt64())&&(juce::int64)offset>=0&&(juce::int64)offset<block&&
            bytes.isArray()&&bytes.size()>0&&bytes.size()<=VSTPlugin::kMHACMidiByteCapacity,
            "invalid declared initial MIDI message/offset");
    for(const auto& byte:*bytes.getArray())
     Require((byte.isInt()||byte.isInt64())&&(juce::int64)byte>=0&&(juce::int64)byte<=255,
             "invalid declared initial MIDI byte");
   }
  } else Require(Get(context->test,"state_setup_midi_by_host").isVoid(),
                 "initial MIDI expectations require the explicit native-initialization mode");
  Require((int)Get(Get(context->test,"channels"),"output")==2,"initial Bespoke slice requires stereo output");
  Require((int)Get(Get(context->test,"channels"),"input")==0||(int)Get(Get(context->test,"channels"),"input")==2,"initial Bespoke slice supports zero or stereo input");
  Require(!Str(context->test,"invocation_id").empty(),"missing invocation nonce");
  auto signal=Get(context->test,"input_signal");auto type=Str(signal,"type");Require(type=="silence"||type=="sine"||type=="impulse"||type=="noise","unsupported input signal");
  Require(std::isfinite((double)Get(signal,"amplitude"))&&std::abs((double)Get(signal,"amplitude"))<=1,"invalid input amplitude");
  auto events=Get(context->test,"stimuli");Require(events.isArray(),"stimuli must be an array");
  for(const auto& event:*events.getArray()) {
   int frame=(int)Get(event,"frame");auto eventType=Str(event,"type");
   Require(frame>=0&&frame<frames,"event outside rendered range");
   if(eventType=="parameter") {
    Require(frame%block==0,"parameter automation must be block aligned");
    Require(!Str(event,"id").empty()&&std::isfinite((double)Get(event,"value"))&&(double)Get(event,"value")>=0&&(double)Get(event,"value")<=1,"invalid parameter automation");continue;
   }
   Require((int)Get(event,"channel")==1,"initial Bespoke fixture supports MIDI channel 1 only");
   Require(eventType=="note_on"||eventType=="note_off"||eventType=="cc","unsupported MIDI event type");
   if(eventType=="cc")Require(frame%block==0&&(int)Get(event,"controller")>=0&&(int)Get(event,"controller")<=127&&(int)Get(event,"value")>=0&&(int)Get(event,"value")<=127,"CC must be bounded and block aligned");
   else Require((int)Get(event,"note")>=0&&(int)Get(event,"note")<=127&&(double)Get(event,"velocity")>=0&&(double)Get(event,"velocity")<=1,"invalid MIDI note/velocity");
  }
  Require(std::isfinite((double)Get(Get(context->test,"expected"),"peak_max"))&&(double)Get(Get(context->test,"expected"),"peak_max")>0,"invalid peak bound");
  context->session=juce::File(Get(context->test,"native_session_path").toString());Require(context->session.hasFileExtension("bsk"),"native project must be .bsk");context->session.getParentDirectory().createDirectory();
  context->report=Object();context->checks=Object();Put(context->report,"schema_version",1);Put(context->report,"case_id",Get(context->test,"case_id"));Put(context->report,"invocation_id",Get(context->test,"invocation_id"));
  Put(context->report,"host","bespoke");Put(context->report,"host_source_sha","e5195c38fdb2a7de5372a5e6d86fc63a0e433450");Put(context->report,"phase",context->phase);Put(context->report,"status","BLOCKED");Put(context->report,"native_session_path",context->session.getFullPathName());
  Put(context->report,"qualification_kind","instrumented-application");Put(context->report,"physical_audio_device",false);
  for(auto key:{"discovery","identity","processing","parameters","state","topology","editor"})Check(key,"BLOCKED","not yet executed");Persist();
  context->startupTrace=context->result.getSiblingFile(context->phase+"-startup-trace.jsonl");context->startupTrace.deleteFile();Put(context->report,"startup_trace_path",context->startupTrace.getFullPathName());
#if defined(_WIN32)
  EnableWindowsExceptionTrace();
#endif
  Persist();StartupCheckpoint("qualification_configured");
  context->prefs=context->result.getSiblingFile(context->phase+"-userprefs.json");var prefs=Object();Put(prefs,"samplerate",rate);Put(prefs,"buffersize",block);Put(prefs,"oversampling",1);Put(prefs,"autosave",false);Put(prefs,"record_buffer_length_minutes",1);Put(prefs,"width",1024);Put(prefs,"height",640);Put(prefs,"max_input_channels",2);Put(prefs,"max_output_channels",2);
  Require(context->prefs.replaceWithText(juce::JSON::toString(prefs,false)),"cannot write isolated preferences");context->started=juce::Time::getMillisecondCounterHiRes();startupWatchdog=std::make_unique<StartupWatchdog>();startupWatchdog->startTimer(500);return true;
 }catch(const std::exception& error){std::cerr<<"MHAC qualification: "<<error.what()<<std::endl;if(context->report.isObject())Finish("FAIL",error.what());return false;}
}
bool Enabled(){return context!=nullptr;}
std::string PrefsPath(){return context?context->prefs.getFullPathName().toStdString():std::string();}
void StartupCheckpoint(const char* stage,const juce::String& detail){
 if(!context||context->startupTrace==juce::File())return;
 lastStartupStage.store(stage);if(context->startupEvents.fetch_add(1)>=64)return;
 const std::lock_guard<std::mutex> lock(startupTraceMutex);
 var event=Object();Put(event,"stage",stage);Put(event,"detail",detail.substring(0,512));Put(event,"monotonic_ms",juce::Time::getMillisecondCounterHiRes());
 context->startupTrace.appendText(juce::JSON::toString(event,true)+"\n",false,false,"\n");
}
bool VerifyGraphics(const juce::String& version,const juce::String& renderer,const juce::String& vendor){
 if(!context)return true;
 StartupCheckpoint("opengl_context_observed",version+" | "+renderer+" | "+vendor);
#if defined(_WIN32)
 juce::Array<var> libraries;
 for(const wchar_t* name:{L"opengl32.dll",L"libgallium_wgl.dll"}){
  var item=Object();Put(item,"name",juce::String(name));wchar_t path[32768]{};
  const auto module=GetModuleHandleW(name);const DWORD length=module?GetModuleFileNameW(module,path,32768):0;
  Put(item,"path",length>0&&length<32768?juce::String(path):juce::String());Put(item,"loaded",module!=nullptr);libraries.add(item);
 }
 Put(context->report,"loaded_runtime_libraries",var(libraries));
#endif
 var graphics=Object();Put(graphics,"opengl_version",version);Put(graphics,"renderer",renderer);Put(graphics,"vendor",vendor);Put(context->report,"startup_graphics",graphics);Persist();
 int major=0,minor=0;const bool supported=std::sscanf(version.toRawUTF8(),"%d.%d",&major,&minor)==2&&(major>3||(major==3&&minor>=2));
 if(!supported){context->graphicsRejected.store(true);Finish("BLOCKED","Observed OpenGL context does not meet Bespoke's requested desktop OpenGL 3.2 requirement: "+version);}
 return supported;
}
bool GraphicsRejected(){return context&&context->graphicsRejected.load();}
void Start(ModularSynth& synth,const juce::String& version,const juce::String& renderer){
 StartupCheckpoint("native_qualification_ready");
 synth.MHACPrepareQualification();var graphics=Object();Put(graphics,"opengl_version",version);Put(graphics,"renderer",renderer);Put(context->report,"graphics",graphics);context->prepared.store(true);
}
void Tick(ModularSynth& synth){
 if(!context||!context->prepared||context->done)return;
 try{
  Require(juce::Time::getMillisecondCounterHiRes()-context->started<90000,"bounded qualification timed out");Require(!synth.HasFatalError(),"Bespoke startup fatal error");
  if(context->stage==0)ScanAndLoad(synth);
  else if(context->stage==1){if(context->module->GetAudioProcessor())PrepareParametersAndState(synth);}
  else if(context->stage==2){if(++context->ticks>=8){EditorWitness();Finish("PASS");}}
  else if(context->stage==3)Render(synth);
  else if(context->stage==4)BeginEditorWitness();
 }catch(const std::exception& error){Check("execution","FAIL",error.what());Finish("FAIL",error.what());}
}
}
