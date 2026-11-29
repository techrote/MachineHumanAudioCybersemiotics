# Bespoke build evidence and independent review — 2026-11-29

**Disposition: Draft/HOLD.** The local Linux host compiles and its supported `--version` command starts successfully. Local graphical application qualification is BLOCKED by the executor's Unix-socket restriction. No authentic MHAC module, generated MHAC `.bsk`, audio render, custom editor, stock application or owner listening acceptance is claimed by this local evidence.

## Exact local candidate

The pinned Bespoke source is `e5195c38fdb2a7de5372a5e6d86fc63a0e433450`, original tree `507d53c3a9be38ac6eb246434f8a58feaa76b035`, with JUCE 7.0.12 at `4f43011b96eb0636104cb3e433894cda98243626`. The final build uses Clang 19.1.7, CMake 3.31.10, Ninja 1.13.0.git.kitware.jobserver-pipe-1, `-O1 -DNDEBUG`, and one compiler job. The compiler, CMake and Ninja executable hashes are preserved in [local-toolchain.json](local-toolchain.json).

The latest [raw build receipt](local-clang-campaign6-build-receipt.json) binds all compiled adapter inputs, original host/dependency commits, exact configure options, actual configured dependency-selection policy, resulting executable SHA-256, and the complete 237-file adjacent resource payload. The [commit binding](local-clang-campaign6-binding.json) verifies every compiled adapter input against the committed blob in infrastructure snapshot `5e8e907fdb40d266d6aa8dcb35472b42a50b8aad`. This is a local host-builder receipt, not a fabricated common-runner campaign receipt. Earlier accepted receipts remain unchanged for their own revisions.

Executable SHA-256: `4e9fefb4824363a2eda38f1f7e632953680d00c564b36b6f632017bf4e7154f0`.

| Compiled input | SHA-256 |
|---|---|
| `upstream.patch` | `a36e2c957abf2efc3ed1bb351bfe901178eb7b9453725985153180f2e16efcbf` |
| `MHACQualification.h` | `1f5d46c8af4d3cb50a65451a02ca689d44ce855ab026989bd166ea583e54a8f3` |
| `MHACQualification.cpp` | `814823d84af7b46bd19e60379daff3ba74d7243cd22a97e5f5f35e8d4e34422c` |
| `build.py` | `d44a73de446dcbc89874824d9244270672b255621c308dc1e4d4b02c5ef0f40b` |

The [campaign-6 build log](local-clang-campaign6-build.log) shows the current qualification source and native application units compiling and linking. The preceding [campaign-5 receipt](local-clang-campaign5-build-receipt.json) and [binding](local-clang-campaign5-binding.json) remain unchanged. The earlier [campaign-4 receipt](local-clang-campaign4-build-receipt.json) and [binding](local-clang-campaign4-binding.json) remain unchanged. The earlier [final-before-policy build log](local-clang-final-build.log) and [receipt](local-clang-final-build-receipt.json) remain historical evidence. The preceding [keyboard revision build log](local-clang-keyboard-build.log) and [receipt](local-clang-keyboard-build-receipt.json) preserve the earlier successful revision. Existing upstream integer-to-float conversion warnings remain visible; no DSP implementation was changed to silence them.

The prior campaign-5 build's supported native `--version` command exited zero in a bounded process, printing Bespoke 1.3.0: [historical process receipt](local-campaign5-version-smoke.json), [stdout log](local-campaign5-version-smoke.log). It used the campaign-5 binary and isolated environment with no display. It proves command startup and dynamic linking only.

## Retained adverse evidence

| Attempt | Observed outcome | Evidence |
|---|---|---|
| GCC 14.2, Release `-O3`, two jobs | `cc1plus` killed while compiling unchanged `ModularSynth.cpp`; consistent with measured local memory pressure. | [Log](bespoke-build-oom-2.log) |
| GCC 14.2, Release `-O3`, one job | `cc1plus` killed while compiling unchanged exprtk-heavy `ModulatorExpression.cpp`. | [Log](bespoke-build-oom-3.log) |
| GCC 14.2, Release `-O1`, one job | The same unchanged exprtk translation unit was killed. | [Log](bespoke-build-gcc-O1-oom.log) |
| Clang 19.1.7, Release `-O1`, one job | Full Bespoke application, exprtk unit and adapter linked successfully; final incremental changes also compiled. | [Current receipt](local-clang-campaign4-build-receipt.json) |
| Local Xvfb | Cannot establish Unix-domain listening sockets; independent AF_UNIX creation returned EPERM. No alternative socket transport or permission workaround was attempted. | [Readiness BLOCKED](local-graphics-blocked.json), [server log](local-xvfb-blocked.log) |
| Windows campaign 3 | Actual MSVC 19.44 host build failed in upstream `CodeEntry.cpp(655)` with C1021 before plugin qualification. | [Failure receipt](campaign3-windows-failure.json), [compiler log](campaign3-windows-build.log) |
| Windows campaign 4 | The same C1021 occurred despite `/Zc:preprocessor` in the actual compiler command; the flag-only correction was disproved. | [Failure receipt](campaign4-windows-failure.json), [compiler log](campaign4-windows-build.log) |
| Windows campaign 5 | Native MSVC build succeeded after the comment correction; startup and both save processes then exited with access violation `0xc0000005` before a completed native Start witness. | [Observed outcome](campaign5-windows-startup-failure.json), [raw startup probe](../evidence/campaign-005/bespoke-windows/startup/startup-probe.json) |

The initial long Clang build completed while adapter source was being reviewed. Its original raw receipt was rejected as non-authoritative because source changed during compilation. The accepted final builds recopied and compiled the final source. `build.py` now snapshots inputs and rejects changed adapter files or copied sources during a build, preventing that discrepancy from becoming accepted provenance.

## Hosted Linux startup witness

Campaign 4 also produced an actual hosted Linux application-initialization witness in run `46279982341`, evidence artifact `15318137510`. The instrumented native executable initialized its real graphical and modular application surfaces under Xvfb, observed OpenGL `4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5` with `llvmpipe (LLVM 20.1.2, 256 bits)`, and then returned the exact deliberate `missing or non-VST3 distribution bundle` refusal. The process terminated with exit 2 in 1.767 seconds.

The [startup probe](../evidence/campaign-004/bespoke-linux/startup/startup-probe.json) marks this diagnostic PASS while retaining the native [adapter failure](../evidence/campaign-004/bespoke-linux/startup/adapter.json). It explicitly gives no module-qualification, negative-control or milestone-completion credit: no MHAC artifact was consumed, no successful plugin-hosting baseline existed, and identity/audio/state/editor checks did not execute. This confirms that Linux CI can reach the real application seam despite the local executor's X socket restriction. Generated isolated-profile defaults, including upstream demo projects and samples, are excluded from the selected evidence and are not presented as MHAC audition deliverables.

## Windows preprocessing correction

Campaign 3 is run `46277624655`, job `141392347010`, evidence artifact `15316402848`, artifact SHA-256 `4173ed960cf61633d330bd6449da1ce2eb0506ad9cab91482c84e62da19d6e92`. The compiler command explicitly sets `BESPOKE_PYTHON_SUPPORT=0` and does not select the conforming preprocessor. This led to a targeted hypothesis that opting into conforming preprocessing might resolve the failure.

Microsoft documents [`/Zc:preprocessor`](https://learn.microsoft.com/en-us/cpp/build/reference/zc-preprocessor?view=msvc-170) as the token-based conforming preprocessor and describes the distinction from traditional behavior in its [preprocessor overview](https://learn.microsoft.com/en-us/cpp/preprocessor/preprocessor-experimental-overview?view=msvc-170). The candidate added this flag only to MSVC C++ compilation of the opt-in Bespoke target.

**Campaign 4 disproved that flag-only correction.** Run `46279982341`, job `141399722451`, artifact `15317617795` (archive SHA-256 `95d22197b888a98075b800c43924ebca193928c27b78ca1074b9345b57b48f68`) produced the same `CodeEntry.cpp(655)` C1021. The [retained compiler log](campaign4-windows-build.log) explicitly contains `/Zc:preprocessor`, `/utf-8`, `/bigobj` and disabled Python support in the failing command. The previous receipt remains unchanged as historical evidence; it is not evidence of a successful correction.

At the pinned source, [`CodeEntry::OnPythonInit`](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/CodeEntry.cpp) contains a multiline C++ raw string holding Python inside the disabled Python-support condition. The only directive-shaped Python comment in that literal is `#else:`; the next line begins `# defined.append`. The observed failure is consistent with MSVC treating the raw-text `#else:` as a conditional directive while skipping that region and then parsing the following Python comment as an invalid preprocessor directive.

The successor correction changes only that Python comment to `# alternative branch intentionally disabled:`. No executable Python, C++ or DSP behavior changes. An [AST-equivalence check](codeentry-comment-correction.json) confirms that the original and corrected Python literals parse to identical syntax trees. The corrected application compiles locally with Clang: [exact-input build receipt](local-clang-campaign5-build-receipt.json), [build log](local-clang-campaign5-build.log). Its native `--version` invocation also exits zero: [bounded receipt](local-campaign5-version-smoke.json), [stdout](local-campaign5-version-smoke.log). These local observations add Linux compilation and startup evidence only. The actual campaign-5 Windows host build subsequently succeeded, establishing that the comment correction passed MSVC; its separate startup failure is retained below.

## Windows campaign-5 startup failure and successor diagnostics

The [observed campaign-5 outcome](campaign5-windows-startup-failure.json) separates successful compilation from runtime failure. Run `46282067556`, job `141406261189`, artifact `15318938073` (archive SHA-256 `9e45b356a6dd92ac5ab5717d8f8a4c51fd73423b2c29c81889eef28542f91f46`) built the real application successfully. The startup probe then exited `3221225477` (`0xc0000005`, access violation) in 0.766 seconds. Both authenticated plugin save attempts exited with the same code before any completed native `Start` witness. No graphics version was observed and no plugin baseline completed.

The empty process logs do not prove an earlier boundary: the pinned release `ofLog` path uses compiled-out `DBG`. Bespoke's own Windows handler can write `crash_*.txt` inside its data profile; those possible files were omitted by campaign 5's whole-profile exclusion. The original phase receipts remained BLOCKED after the crash because they were initial receipts. The common runner now classifies an unexpected process exit as FAIL and retains the original reported status; historical evidence is preserved verbatim.

Campaign 6 adds phase-local startup checkpoints around actual window/member construction, preferences, audio-device type enumeration, OpenGL callback entry, every NanoVG context result, resource loading, Push2 framebuffer setup and `ModularSynth::Setup`. The probe observes actual OpenGL version, renderer and vendor before NanoVG. An observed context below the application's requested desktop OpenGL 3.2 requirement is explicitly BLOCKED, with drawing suppressed only for that rejected context. Valid contexts continue through the unchanged native pipeline. This does not establish that missing OpenGL caused campaign 5.

The opt-in Windows exception observer records at most four first-chance access/illegal-instruction/in-page/divide exceptions, their code/address/module offsets and a bounded observer stack, then returns `EXCEPTION_CONTINUE_SEARCH`. It changes no exception-handling decision and collects no memory dump. Startup JSONL is limited to 64 entries with bounded detail text. Common orchestration separately retains only bounded native crash text files, excluding unrelated profile resources. The diagnostic candidate compiles locally; its Windows-only observer and actual startup outcome require campaign-6 evidence.

## Source review corrections

| Finding | Candidate correction | Evidence limit |
|---|---|---|
| Generic editor edits before both baseline renders could reset opaque state and conceal restoration defects. | Both adapters perform state, parameter and audio observations before optional editor mutation. Bespoke also observes native window/editor destruction. | Actual editor success still requires a graphical run. |
| Matching audio could be host bypass/pass-through. | Instrumentation counts successful native plugin processing returns and actual processed buffer frames, for the exact instance. | Counts do not themselves prove every DSP expectation. |
| Seeded noise differed between hosts. | Shared xorshift32 algorithm, shifts 13/17/5 and zero-seed mapping. | Cross-host audio equality is not imposed on differing application semantics. |
| Parameter identity matching permitted order ambiguity. | Complete count, ID, name and order are checked directly and by the common runner. | Stable identity is separate from semantic control testing. |
| Bespoke topology initially filtered only qualification-named modules. | Reject unexpected serializable root/UI modules, inventory root modules, inspect exact audio targets and keyboard note receiver. | Broad multi-instance/parallel graphs remain outside this slice. |
| A resource directory could change behind a cached executable hash. | Complete adjacent resource payload is captured and checked against pinned source; common orchestration verifies it. | OS runtime-library/toolchain provenance has its separate receipt. |
| Applied patch verification could omit staged modifications. | Compare full `git diff HEAD`, reject unexpected untracked source/dependency files and verify owned generated copies. | An old host patch in an existing source root is rejected; use a fresh root for changed patches. |
| Cached CMake settings could select system dependencies despite verified vendored pins. | Force all system-dependency switches OFF, force the pinned JUCE directory, validate the resulting CMakeCache policy and retain actual configured values in the receipt. | A fresh hosted root was unaffected; owner reuse is now checked explicitly. |
| JUCE on Windows can describe the exact inner VST3 library instead of its bundle directory. | Retain the raw observed path and accept only the exact extracted bundle or exact existing manifest-declared binary, with a recorded path kind. | The common validator rejects sibling, parent and suffix substitutions; current Windows runtime still needs campaign execution. |

The independent Element source review confirmed that native `GraphManager::setupNode` restores plugin state before deferred preparation, `savePluginStates` delegates to the real node serializer, `.els` uses the native Session codec, and the restore branch observes case values without reapplying settings. Its editor factory creates the editor belonging to the real node processor. The editor-ordering correction above removes a concrete state-test confound. These are source-reviewed properties, not substitutes for the actual hosted campaign.

## Independent stopped-state review

The Bespoke specialist independently decoded the actual Element campaign-4 `.els` snapshots and their JUCE `VST3PluginState` component payloads. The [review receipt](element-stopped-state-independent-review.json) binds the native project, XML and phase-report hashes. Both snapshots contain only `IComponent` state. Golden Receipt retains its default Span/Gain values (approximately 0.4/0.7) despite observed save-controller values 0.5/0.5. Freeze Socket retains defaults for Depth, Mix, Step A, Step B and Step D despite the requested controller edits. The fresh restore reports fail their parameter comparison.

The exact frozen [plugin and engine sources](element-stopped-state-independent-review.json) explain this mechanism: controller edits enter the processor through processing-time parameter queues, and `getState` reads the component's published state bridge. No controller `getState` override persists those stopped edits independently. This is an observed stopped-save fidelity failure; changing the test order must not erase it. Bespoke's current stopped-save sequence is similar, but this review does not claim a Bespoke reproduction before its actual Windows execution.

A separately named active-state case can declare one silent, no-MIDI native callback before save and an identical callback after fresh-load parameter observation, with exact separate callback/frame evidence. For the reviewed 48 kHz/256-frame fixtures, source inspection supports that as a useful active-save comparison; actual processing and sample comparison remain authoritative. It would not prove stopped-host editing, preserve arbitrary transient DSP history, or make the original stopped cases pass.

## Native keyboard scope

The instrument project recipe now creates real `KeyboardDisplay` → note cable → `VSTPlugin` → audio output modules. It validates that the keyboard's native receiver list contains exactly the instantiated VSTPlugin. Deterministic notes call the existing scheduled `INoteSource::PlayNoteOutput(note, true)` API, preserving first-block note-off timing through the native `NoteOutput` queue/cable path. CC uses the native note-source forwarding method. Fixture event counts are dispatch evidence; a physical key-click witness is not claimed.

Keyboard UI input is disabled during rendering, while the saved native audition retains an enabled keyboard for owner exploration. This enhancement compiles locally. Its actual saved-project/audio behavior still needs the graphical CI application run. Native recipes alone are not represented as already generated audition projects.

## Font licensing observation and cache hold

[Read-only font metadata](font-license-observations.json) binds the three bundled TrueType files to the pinned host source. `frabk.ttf` and `frabk_m.ttf` carry ITC Franklin Gothic/Microsoft copyright notices and direct the reader to the vendor for license restrictions. A matching redistribution grant was not found in the inspected source/resource text. `iosevka-type-light.ttf` explicitly identifies SIL OFL 1.1 in its metadata. These observations do **not** establish that upstream lacks permission or that any upstream distribution is unlawful.

The fonts are actual adjacent runtime resources loaded by `SynthGlobals.cpp`; they are not embedded into the executable. That packaging detail does not establish a grant to redistribute them inside a bundled build/cache. Microsoft's [font redistribution FAQ](https://learn.microsoft.com/en-us/typography/fonts/font-faq) distinguishes document embedding from application distribution and directs users of fonts obtained with other applications to those applications' licenses. The recorded document-embedding flags are not evidence of a separate application redistribution grant.

The principal campaign therefore holds Bespoke binary-cache publication and modified-host binary delivery pending font-grant/packaging verification, while source builds and independently inspectable runtime evidence continue. This does not change MHAC plugin licensing. Source availability, GPL notices and an archive of corresponding source are not presented as substitutes for resolving the separate font permission question. The malformed psmove COPYING packaging issue described in the adapter README remains another inventory item.

## Remaining boundaries

Bespoke M0/M1 application qualification remains open until an admitted artifact executes in the actual host. The four-platform matrix and authentic artifact eligibility are tracked by the principal campaign report. Multi-plugin instrument/effect chains, parallel routing, multiple instances, modulation sources beyond this keyboard cable, non-stereo layouts, exact note/tail segments, latency/bypass behavior, semantic speech-editor changes, stock application opening and physical owner audition are separate successor work. No catalogue, mainline or release promotion is authorized by this evidence.
