# Element application integration adapter

This opt-in console application runs **Element's real host library**. It is an
instrumented-host witness, not a stock application or physical listening result.
The shared runner supplies an authentic extracted distribution and bounds each
process. No MHAC plugin is compiled here.

## Source and dependency pins

| Component | Exact revision |
|---|---|
| Element | `b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac` |
| Element source tree | `43549483a09e5cd925e7aeeaeb6d2ad134c92164` |
| JUCE 8.0.13 | `7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2` |
| sol2 | `c1f95a773c6f8f4fde8ca3efe872e7286afe4444` |
| CLAP JUCE extensions | `645ed2fd0949d36639e3d63333f26136df6df769` |
| CLAP | `df8f16c69ba1c1a15fb105f0c5a2e5b9ac6be742` |
| CLAP helpers | `7b53a685e11465154b4ccba3065224dbcbf8a893` |

`build.py` validates pristine source and recursive pins, forces the pinned JUCE
and sol2 source directories instead of accepting an arbitrary system package,
and emits dependency trees, build options, generated override hashes and the
actual executable hash. Element's bundled Lua, scripts, LV2 and other in-tree
code are covered by the exact source tree; JUCE's bundled VST3 SDK and codec
dependencies are covered by its tree and upstream licence inventory.

Checkouts must be pristine, including untracked and ignored files. Element's
native CMake sources use recursive file discovery, so an extra source file
could otherwise enter a build without changing the recorded Git commit/tree.
Keep build directories outside every host and dependency checkout.

## Why this seam

The pinned [upstream console test target](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/test/CMakeLists.txt)
links `test_element` to `kv::element`. Its
[graph tests](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/test/GraphNodeTests.cpp)
render real `GraphNode` graphs offline, and its
[session load tests](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/test/SessionLoadBenchTests.cpp)
exercise `GraphManager::setNodeModel` and state restoration. The adapter adds a
small separate console target against that same library, avoiding an extra
Boost test main and unrelated test-suite compilation. A delayed CMake include
adds the target without editing the upstream checkout.

The execution chain is `Context::plugins()` → VST3 discovery →
`GraphManager::addNode` → `PluginManager::createGraphNode` → Element's
`AudioProcessorNode` → `GraphNode::render`. Native graph and session storage use
`GraphManager::savePluginStates`, `Session::writeToFile` and
`Session::readFromFile`. The adapter does not construct a generic JUCE processing
graph or replace Element's model/engine binding.

Discovery is deliberately restricted to the supplied absolute bundle. It uses
the VST3 format registered by Element's plugin manager inside the separately
bounded qualification process. It does **not** claim to exercise the stock
background scanner coordinator or its subprocess-blacklist UI. That is a
separate upstream test/stock-app surface.

## Native facilities and limits at this pin

| Area | Inspected native facility and qualification implication |
|---|---|
| Build | CMake ≥3.26, C++20, Boost ≥1.74 headers, JUCE, sol2 and recursive CLAP dependencies. Tests and plugin versions are optional. |
| Scan isolation | `PluginScanner` supports a child-process scanner, launch/per-plugin timeouts and failed-file tracking. `PluginScannerTests` includes malformed, crashing and hanging modules. The current adapter's whole-process boundary is separate from this stock scanner path. |
| Audio and MIDI | `GraphNode` manages Element processors, ports, routing, MIDI pipes, render sequences and native connection rules. Offline deterministic callbacks need no physical soundcard. |
| Parameters | Actual `HostedAudioProcessorParameter` format IDs and names are inventoried; normalized values use host change gestures. Parameter stimuli are accepted at processing-block boundaries only. |
| State | `.els` is a gzip-compressed JUCE ValueTree written by native `Session`; `.elg` is a graph document. Native restore can create missing-plugin placeholders, which this adapter rejects explicitly. |
| Editors | Element's `NodeEditorFactory::createAudioProcessorEditor` selects the advertised custom editor or its genuine generic parameter inspector. The adapter exercises the returned wrapper's show/focus/repaint/capture/close lifecycle. In the generic inspector it changes a real slider through the existing UI callback, checks the plugin parameter changed, then restores the value. For an advertised custom editor, native VST3 attachment remains BLOCKED: JUCE keeps the `IPlugView::attached` return private, and visible wrapper state cannot establish success. A JUCE component snapshot may omit native child-window pixels and does not prove visual contents. Plugin-owned controls and stopped speech-text editing need a separate interaction recipe and remain unqualified. |
| CLI | `Application::maybeOpenCommandLineFile` supports a session `.els` or graph `.elg` path. The adapter's `--mhac-*` flags belong only to this new console target. They are not stock Element flags. |
| Scripting/remote | Element embeds Lua/sol2, DSP/script nodes and OSC nodes. `OSCService` has sample-rate handling, while its inspected application-command receiver is a no-op. No supported deterministic stock offline-render command was found. |
| GUI on Linux | JUCE GUI initialization still requires an X11 environment for reliable graphical tests. Use Xvfb/software rendering for CI; absence does not become editor PASS. |
| Windows | Windows x64 MSVC and JUCE GUI facilities; ASIO and VST2 are disabled in this adapter build. Native CSIDL profile paths require the explicit isolation seam below. |

Primary source: [build options](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/cmake/Element.cmake),
[plugin manager](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/src/pluginmanager.cpp),
[graph manager](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/src/engine/graphmanager.cpp),
[session codec](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/src/session.cpp),
[application CLI](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/src/application.cpp),
[OSC service](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/src/services/oscservice.cpp).
This is a source inspection of those specific paths, not a claim that every
Element facility was audited.

## Identity and process fidelity

The processor CID is read from the VST3 preset header generated by JUCE's actual
held component via `getVST3Client()->getPreset()`. At the pinned JUCE source this
calls `PresetFile::savePreset` with `holder->cidOfComponent`. Controller identity
is read from the actual component's `getControllerClassId`. These observations
are compared with the expected identities; the input CID or `moduleinfo.json`
is never copied into a report as a runtime observation. The full parameter
inventory is likewise read from the loaded instance. See the pinned
[JUCE host implementation](https://github.com/juce-framework/JUCE/blob/7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2/modules/juce_audio_processors_headless/format_types/juce_VST3PluginFormatImpl.h).

The raw runtime `loaded_module_path` is retained before checking it. At this
JUCE pin Windows resolves a bundle by recursively finding its module binary;
Linux resolves its architecture-specific `.so`. `fillInPluginDescription` then
uses that actual module file. The adapter accepts exactly the supplied bundle
path or the manifest's exact relative `module_binary` within that bundle, and
records which matched. It never accepts an arbitrary descendant or sibling.
The common runner independently verifies the complete payload and the same
exact path alternatives. This corrects an observed Windows campaign refusal
that happened after genuine instantiation but before the initial bundle-only
path assertion.

The adapter requires the complete parameter count and order, not an expected
subset. A generated copy of Element's native `graphbuilder.cpp` observes the
return from each actual plugin `processBlock` call. Only the exact loaded
instance counts; bypass calls are excluded. Exact block and frame totals are
required, with the graph and plugin node enabled, unmuted and unsuspended and
oversampling fixed to one. Effect input passing through a disabled or bypassed
node therefore cannot establish processing success. The generated source hash
is part of the build receipt. Measured WAV files and metrics are retained before
case-specific signal bounds are enforced, including deliberate no-signal
negative controls.

The original stopped-save cases edit parameters and write `.els` before any
processing callback.
The restore phase reads the saved session, reconstructs the native graph and
checks parameters without reapplying case settings. The common runner starts a
new OS process, supplies a unique invocation ID, and compares topology,
parameters and audio. A save-only result cannot establish fresh-process state
fidelity. Optional editor-control interaction runs only after native saving and
all audio/parameter observations in each process. This ordering prevents a UI
edit from resetting hidden plugin state before both renders and masking a
restoration defect; the native session is not rewritten by the editor witness.

An additional, explicitly requested `state_setup: one_silent_processing_block`
scenario has a narrower parameter-state purpose. It observes the complete
parameter inventory before any callback, processes exactly one declared block
of silent input with no MIDI or stimulus automation, and saves the native
session after that callback. Restore loads the native session and verifies the
parameters **before** executing the same declared block. The setup block has
its own WAV, actual callback/frame counters and ordered lifecycle receipt;
primary rendering still accounts for its own declared frames independently.
Counters are armed at actual instance creation and are not reset between the
setup and primary renders. Original cases without this field still save before
any processing and retain their stopped-state failures.

This policy is motivated by the actual frozen Golden Receipt and Freeze Socket
source: their state formats persist parameters, not transient voices or clock/
capture history, and their linear gain slews settle within the selected
256-frame/48-kHz block. The campaign's actual waveform comparison must still
establish equivalence. This is not an arbitrary DSP-state continuation test,
and the policy is not assumed appropriate for other plugins. See the exact
[Golden Receipt engine](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/df0175aa80487423d3dc9048e98b5de3c2bb1ad5/tools/experimental/instrument-foundry/golden-receipt/engine.hpp)
and [Freeze Socket engine](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/df0175aa80487423d3dc9048e98b5de3c2bb1ad5/tools/experimental/signal-foundry/freeze-socket/freeze.hpp).
Neither the policy nor improved failure diagnostics alter the frozen plugins.
Failed parameter verification retains the observed full inventory and the exact
mismatching ID, name, expected value and actual value before returning FAIL.

The first implemented graph is one instrument or effect between native MIDI/
audio inputs and stereo audio outputs. It supports zero/stereo input and stereo
output. Serial instrument/effect chains, parallel routes, sidechains, changing
block sizes within a case and multi-instance graphs are not covered by this
first graph fixture. No universal nonzero expectation is applied: signal limits
come from each case.

## Settings isolation seam

`Context` creates a log at construction, before settings can be redirected.
On Windows JUCE resolves profile directories with native CSIDL APIs, so changing
`APPDATA` alone is not a reliable isolation mechanism. `target.cmake` compiles a
copy of the pinned `src/datapath.cpp` with two narrowly scoped early returns:
`applicationDataDir` and `defaultUserDataPath` resolve inside the mandatory
absolute `MHAC_QUALIFICATION_ROOT`. Actual settings are then assigned an absolute
folder through Element's inherited `ApplicationProperties` API. The original
source remains untouched, and generated-copy hashes are recorded.

A third generated source copy changes only the native `GraphManager` failure
alert when the qualification isolation variable is present: failed plugin
instantiation is logged and returned to the adapter's structured failure path
without opening an unattended modal dialog. A real local diagnostic exposed
why this is necessary: module-info discovery could find a class in an authentic
Windows bundle on Linux, while native instantiation failed and the failure
dialog crashed without a display. This adverse result is retained; discovery
alone is never reported as successful hosting. The normal upstream application
and its failure UI remain unchanged in the separate stock build.

This library is instrumented. The optional `--build-stock-app` makes a **separate
unmodified build** with no injection; a stock smoke must be reported separately
and should run in a disposable OS profile. It cannot inherit an adapter PASS.

## Building and running

Linux dependencies follow the pinned upstream
[build guide](https://github.com/kushview/element/blob/b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac/docs/building.md):

```sh
sudo apt-get install build-essential cmake ninja-build pkg-config libboost-dev \
  libasound2-dev libjack-jackd2-dev ladspa-sdk libcurl4-openssl-dev \
  libfontconfig1-dev libfreetype-dev libx11-dev libxext-dev libxrandr-dev \
  libxcomposite-dev libxinerama-dev libxrender-dev libxcursor-dev \
  libglu1-mesa-dev mesa-common-dev xvfb

git -c core.autocrlf=false clone https://github.com/kushview/element.git element
git -C element checkout --detach b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac
python tools/experimental/vst-host-qualification/adapters/element/build.py \
  --source element --build build/element --output build/element-build.json --jobs 2
```

On Windows run the same Python build command from an x64 MSVC developer shell,
with CMake, Ninja and Boost headers available (`BOOST_ROOT` when needed). CMake's
platform-independent adapter entry point is unchanged.

The common runner should normally launch the resulting executable. Its direct
interface is:

```sh
mhac_element --mhac-case /absolute/case.json \
  --mhac-output /absolute/save/result.json --mhac-phase save
mhac_element --mhac-case /absolute/fresh-case.json \
  --mhac-output /absolute/restore/result.json --mhac-phase restore
```

Set `MHAC_QUALIFICATION_ROOT` to a fresh absolute directory for each process.
Linux GUI runs should be wrapped in `xvfb-run -a`. The case must declare
`schema_version`, `case_id`, `invocation_id`, `module_path`, `native_session_path`,
`module_binary` (the exact relative payload binary),
`plugin` (name, processor class ID, type and parameter IDs/names), sample rate,
block size, frame count, input/output channel counts, input signal and stimuli.
Optional `parameters` contains normalized settings; `exercise_editor` requests
an actual editor lifecycle attempt after the core state/audio observations.
`editor.kind` distinguishes `element_generic_parameter_editor` from
`advertised_custom_editor_wrapper`. The custom path records actual wrapper
visibility but leaves `editor` and `custom_plugin_editor` checks `BLOCKED` until
native attachment is independently observed. `custom_plugin_editor` is `SKIP`
when the plugin supplies none; real generic-slider qualification remains
separate. The shared contract is authoritative.

## Licensing and redistribution

Element source and this derivative integration are GPL-3.0-or-later. The pinned
[JUCE licence](https://github.com/juce-framework/JUCE/blob/7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2/LICENSE.md)
offers AGPLv3 or a commercial licence; this open-source build uses the AGPLv3
path. CLAP and its helper/extension repositories use MIT; sol2 uses MIT; Boost
uses the Boost Software License. Preserve Element's complete `LICENSES` and
JUCE's bundled dependency notices, including the bundled SDK/codecs.

Do not redistribute an adapter or modified host binary by itself. Any binary
delivery must include the complete corresponding source for its exact host,
dependencies, generated override recipe, build files and required notices, in
accordance with the applicable licences. Build receipts and source links alone
are not claimed to satisfy source-delivery obligations. This does not relicense
MHAC plugin implementations or frozen distributions.
