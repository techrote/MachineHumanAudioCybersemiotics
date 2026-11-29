# Bespoke instrumented application adapter

**Disposition: Draft/HOLD.** This adapter extends the pinned BespokeSynth application. A successful build, successful scan, and successful hosting case are distinct results. The common runner is responsible for artifact eligibility, immutable extraction, process termination, fresh-process restoration, audio comparison, negative controls and aggregate disposition.

## Source and build identity

| Item | Exact identity |
|---|---|
| Upstream | [BespokeSynth/BespokeSynth](https://github.com/BespokeSynth/BespokeSynth) |
| Commit | `e5195c38fdb2a7de5372a5e6d86fc63a0e433450` |
| Tree | `507d53c3a9be38ac6eb246434f8a58feaa76b035` |
| Upstream commit | 2026-11-28, “support MPE output from plugin note cables (#2181)” |
| JUCE | `4f43011b96eb0636104cb3e433894cda98243626`, CMake version 7.0.12 |
| Build | CMake, C++17, native Windows x64 or Linux x86-64 |
| Adapter gate | `BESPOKE_MHAC_QUALIFICATION=ON`, default OFF |
| Initial options | Python disabled; desktop plugin hosting enabled; VST2, ASIO and SpaceMouse SDK paths empty |

The complete recursive gitlink map is pinned in `build.py` and the shared host lock. The adapter does not write into submodules. Its exact parent-source patch is verified before each build. Build receipts include the original source tree, recursive source commits, adapter and patch hashes, configure command, executable path/hash, adjacent runtime resource payload hashes and CMake version. The shared builder adds toolchain and cache identities.

```sh
git clone -c core.autocrlf=false https://github.com/BespokeSynth/BespokeSynth.git bespoke-source
git -C bespoke-source checkout --detach e5195c38fdb2a7de5372a5e6d86fc63a0e433450
git -C bespoke-source submodule update --init --recursive
python adapters/bespoke/build.py --source bespoke-source --build bespoke-build --output bespoke-build.json --jobs 2
```

Run Windows commands from an x64 Visual Studio developer shell with CMake and Ninja available. The same Python entry point works on Windows. No proprietary VST2/ASIO SDK is required by this build. The opt-in MSVC C++ target uses `/Zc:preprocessor`, but actual Windows campaign 4 showed that this flag alone did not resolve the disabled Python raw-string failure. The patch additionally rewords one directive-shaped Python comment without changing the parsed Python syntax tree; actual campaigns 5 and 6 compiled the native Windows host successfully. The observed failures and correction are recorded in [build evidence](../../reports/bespoke/REVIEW-AND-BUILD-20261129.md).

Windows campaign 6 observed the hosted runner's real `1.1.0 / GDI Generic / Microsoft Corporation` context and refused it before NanoVG initialization. This is a graphics BLOCKED result, with no plugin discovery or processing credit. Campaign 5's earlier access violation remains separate adverse evidence; the later observation does not retroactively prove its cause.

The Windows CI successor opts into a confined source-built software renderer:

```sh
python adapters/bespoke/build.py --source bespoke-source --build bespoke-build --output bespoke-build.json --jobs 3 --windows-software-opengl
```

This option requires Windows x64 CPython **3.12.10**, the initialized MSVC/Windows SDK environment and Ninja. `windows-opengl-lock.json` pins official Mesa **26.2.8** source, the upstream WinFlexBison generator archive and all Python build-tool wheels. `provision_windows_opengl.py` verifies each archive, builds only WGL softpipe with download-disabled Meson subprojects, and copies **`opengl32.dll` and `libgallium_wgl.dll` beside the isolated application**. Configure and compile processes are bounded; source/tool trees, effective options, imports, notices and DLL hashes are receipted. It uses a short per-job temporary source/build directory outside the host checkout. It does not change the registry or system OpenGL files. The common runner verifies the actual loaded DLL paths and software-renderer/version witness. The implementation is a pending Windows experiment until an actual successor campaign records those results; the research and limits are in [the source review](../../reports/bespoke/MESA-WINDOWS-CONTINGENCY.md).

Linux requires the pinned source dependencies plus the usual JUCE audio/X11/OpenGL development packages: ALSA, JACK, curl, FreeType, X11/XComposite/XCursor/XExt/Xinerama/XRandR/XRender, OpenGL/GLU and libusb. The shared CI installs these explicitly. Qualification needs a working display/OpenGL context: use Xvfb with software Mesa on Linux. There is no physical audio-device dependency in this mode. Keep `CMAKE_BUILD_PARALLEL_LEVEL` bounded: JUCE's configure-time juceaide build otherwise may use unbounded parallelism.

## Why an application extension is necessary

The pinned [Main.cpp](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/Main.cpp) exposes help/version, `.json` preferences, `.bsk`/`.bskt` project startup, and `-o/--option` preference overrides. These are stock interfaces. It has no supported offline render flag. The application has Python scripting, console commands and modular controls, but those facilities do not provide a bounded artifact-driven native-session/fresh-process rendering contract.

The extension adds `--mhac-case`, `--mhac-output` and `--mhac-phase save|restore` **only to the instrumented build**. These are not claimed as upstream-supported flags. `MainContentComponent` performs normal resource, GL and `ModularSynth` setup, then omits hardware device initialization. It invokes deterministic buffers through the actual `ModularSynth::AudioIn` and `AudioOut` pipeline on the message thread. The production `VSTPlugin::Process` method still handles plugin processing, parameter controls, MIDI conversion and native cable routing.

Stock Bespoke and Element both use JUCE; their application graphs and session systems are different, while their low-level VST3 hosting is not fully independent.

The pinned top-level and application CMake files do not register a native Bespoke application test executable or CTest hosting cases. Vendored JUCE, JSONcpp, pybind11 and tuning-library contain their own tests; those do not establish application integration. The upstream [Azure pipeline](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/azure-pipelines.yml) builds Windows, Linux and macOS and runs a code-quality lane. Its definition is build/package evidence, not a pre-existing automated VST audition contract.

## Source-observed seams and application behavior

| Area | Upstream facility and adapter use |
|---|---|
| Discovery | `ModularSynth::GetAudioPluginFormatManager`, `KnownPluginList::scanAndAddFile`; exact extracted bundle only |
| Stock isolation | `VSTScanner` normally supports a child scanner process; this mode scans inside its separately bounded qualification subprocess and does not claim to test the stock scanner IPC |
| Instantiation | Native layout creates `VSTPlugin`; `SetVST` → async `createPluginInstanceAsync` → `OnPluginCreated` |
| Processing | Real module graph: keyboard note cable → instrument → output; or audio input → effect → output, ordered by `ArrangeAudioSourceDependencies`; actual plugin callback and frame counts observed |
| MIDI | Instrument: real `KeyboardDisplay` module's scheduled `INoteSource::PlayNoteOutput(note, true)` and `SendCC` traverse native note cables to the exact `VSTPlugin` receiver; effect fixtures retain native direct MIDI input when declared |
| Parameters | Native Bespoke `paramid_*` slider creation and `SetValue`, which calls `VSTPlugin::FloatSliderUpdated` |
| Full processor identity | Loaded JUCE instance's `ExtensionsVisitor::VST3Client::getPreset()` stores actual processor CID in the VST3 preset header; never copied from the request |
| Full controller identity | Loaded component's `IComponent::getControllerClassId`, converted using Steinberg FUID |
| State | Native `ModularSynth::SaveState` / `CompleteQueuedSaveState` and `LoadState`; `ModuleContainer` and `VSTPlugin` serializers retained |
| Editor | Real Bespoke open button → `VSTPlugin::Poll` → `VSTWindow`; returned wrapper lifecycle and generic control-to-parameter mutation/restoration observed. Native custom-view attachment and plugin-owned authoring interaction remain BLOCKED without direct witnesses. |
| Settings | Explicit generated preferences plus `BESPOKE_DATA_DIR`; application properties stored under the result folder |

Source authorities: [ModularSynth](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/ModularSynth.cpp), [VSTPlugin](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.cpp), [VSTScanner](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTScanner.cpp), [VSTWindow](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTWindow.cpp), [JUCE VST3 implementation](https://github.com/juce-framework/JUCE/blob/4f43011b96eb0636104cb3e433894cda98243626/modules/juce_audio_processors/format_types/juce_VST3PluginFormat.cpp).

By default, the native `.bsk` is saved while stopped, after parameter edits and **before any processing**. The restore phase reads the same `.bsk` in a fresh application process and observes restored values before any reassignment. Native module types and cable targets are checked, and the native serialized layout is retained. Parameter observations identify the pre-render state separately from post-render automation results. Every automation event records its frame, parameter identity and observed normalized value. The wrapper must compare the two topology and audio witnesses and verify the save process terminated before launching restore. Optional editor mutation is performed only after all state, parameter and audio observations in each phase; it cannot reset plugin state before the restoration witness. Native window closure is also observed, including destruction of the owned editor.

A separately named case may explicitly declare `state_setup: "one_silent_processing_block"`. It observes the complete parameter inventory and requires zero prior native plugin callbacks, then runs exactly one silent-input, no-MIDI `ModularSynth::AudioIn`/`AudioOut` block before saving. Fresh restore observes the restored values before any callback or reassignment, then executes the identical declared block. The report retains a separate setup WAV, measured signal values, actual callback/frame deltas and the order of native load, parameter verification, setup, save and primary rendering. Primary render counts exclude this declared setup. This optional active-save case does not alter the original stopped case or establish stopped-edit fidelity; the independently observed frozen-plugin stopped-state failure remains adverse evidence. No direct plugin callback or hidden warmup substitutes for the native application pipeline.

## Case execution

Use the common artifact runner for normal qualification. Direct low-level invocation is useful only for debugging:

```sh
MHAC_QUALIFICATION_ROOT=/absolute/isolated BESPOKE_DATA_DIR=/absolute/isolated/bespoke \
  xvfb-run -a /absolute/BespokeSynth \
  --mhac-case /absolute/runtime-case.json \
  --mhac-output /absolute/save-result.json \
  --mhac-phase save
```

Launch a new process with `--mhac-phase restore`, the native project path retained in the case, and a new invocation nonce. The direct command does not itself perform archive/provenance validation, timeout enforcement or the cross-process audio comparison; those remain the common runner's responsibility. It must never be used to bypass that runner for a promotion gate.

The extension writes an initial BLOCKED receipt before creating the application. Every run must supply a unique `invocation_id`; the report echoes it. The parent enforces a hard timeout; the app also has a 90-second total stage watchdog. A separate 30-second startup watchdog reports BLOCKED if graphics/resource initialization never completes; this does not replace the outer process timeout for a blocked message loop. Unsupported formats, absent modules, wrong identities, wrong parameter sets, unexpected channel layouts, absent native projects, broken routing and unsuitable signal values produce failure. Optional editor checks are explicitly PASS/BLOCKED/SKIP. A generic host-generated editor does not count as a custom plugin editor. When Bespoke opens its genuine generic parameter editor, a visible slider is changed and restored and its actual plugin parameter is observed. This is reported as `editor_witness.kind = host-generic` with `plugin_custom_editor = SKIP`; a native plugin-provided editor is recorded separately as `plugin-custom`.

## Initial slice boundaries

This initial adapter supports stereo output, fixed sample-rate/block-size processing, a whole number of blocks, channel-1 note stimuli and block-aligned MIDI CC and native parameter-slider automation. Inputs are silence, sine, impulse or seeded xorshift32 noise (shifts 13, 17, 5; zero seed maps to 1), shared with the Element adapter. It uses one plugin instance and the application's native input/output modules. Instrument projects also contain the native `keyboarddisplay` module, so the owner can click or type notes after opening the project. The fixture invokes its existing scheduled note-output API; no physical keyboard click is claimed. Its exact single note receiver is checked during save and restore. Keyboard UI input is disabled while deterministic rendering runs and restored afterward; the native saved audition retains an enabled keyboard. It exercises native stopped-host parameter saving and the separately declared active-save protocol; it does **not** yet establish speech text editing through the plugin editor.

Still to qualify or implement: multi-plugin instrument/effect chains, parallel audio paths, multiple simultaneous instances, additional modular MIDI control sources, arbitrary modulation-source cable routing, non-stereo configurations, stock-application execution, stock scanner crash isolation, programmatic semantic editor controls, transport-tempo variations, exact note-tail segment expectations, plugin latency compensation, bypass and malformed-state campaigns. These are explicit M1/M3 gaps; a single passing native graph does not complete them.

The native project is emitted at execution time against the authenticated extracted module location. A committed JSON recipe is not represented as an already saved `.bsk` audition. Moving the distribution to another absolute path requires rescanning/regenerating the project; fresh-process qualification uses the original verified path.

## Licensing and redistribution

Bespoke source file headers specify GPL-3.0-or-later; the root `LICENSE` contains GPLv3. This adapter and patch are GPL-3.0-or-later and remain separate from MHAC plugin implementation files. JUCE 7 offers its GPLv3 route; proprietary optional SDK integrations are omitted. Ableton Link is GPL-2.0-or-later, xwax GPLv3, libusb LGPL-2.1, and other vendored components carry their own licenses. Preserve the complete pinned source and license notices, including embedded JUCE codec and VST SDK notices, when preparing any distributable modified host.

`build.py` creates a local build receipt, not a binary redistribution approval. The principal mission permits owner-local source builds but currently holds Bespoke hosted binary-cache publication and modified-host binary delivery. Bundled Franklin Gothic font metadata directs users to the vendor for license restrictions, and this mission has not identified a matching redistribution grant. This evidence gap does not assert that upstream lacks permission; see the [licensing observation](../../reports/bespoke/REVIEW-AND-BUILD-20261129.md#font-licensing-observation-and-cache-hold). Complete corresponding-source packaging and license inventory are also required before any binary distribution. Do not upload a binary-only modified Bespoke artifact.

An upstream packaging anomaly was observed: `libs/psmove/COPYING` at this pin is an HTML GitHub page rather than a plain license document. The actual `include/psmove/psmove.h` header contains a two-clause BSD license; Linux/Windows build the dummy backend. Retain the malformed COPYING file as adverse packaging evidence and preserve the header notice before preparing a binary distribution. This adapter does not silently replace that upstream file.

## Custom editor observation boundary

The optional custom-editor path opens, shows, focuses, repaints and closes the
actual Bespoke VSTWindow/JUCE wrapper. Pinned JUCE 7 keeps the result of
`IPlugView::attached` private; a visible wrapper alone does not establish that
the native plugin view attached successfully. The adapter therefore records
native attachment and plugin-owned authoring interaction as BLOCKED until those
have direct witnesses. This reporting correction leaves the actual generic
parameter-editor control path and core processing/state behavior unchanged.
See [the source review](../../reports/bespoke/custom-editor-attachment-evidence-review.json).
