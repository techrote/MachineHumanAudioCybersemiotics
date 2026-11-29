# Bespoke build evidence and independent review — 2026-11-29

**Disposition: Draft/HOLD.** The local Linux host compiles and its supported `--version` command starts successfully. Local graphical application qualification is BLOCKED by the executor's Unix-socket restriction. No authentic MHAC module, generated MHAC `.bsk`, audio render, custom editor, stock application or owner listening acceptance is claimed by this local evidence.

## Exact local candidate

The pinned Bespoke source is `e5195c38fdb2a7de5372a5e6d86fc63a0e433450`, original tree `507d53c3a9be38ac6eb246434f8a58feaa76b035`, with JUCE 7.0.12 at `4f43011b96eb0636104cb3e433894cda98243626`. The final build uses Clang 19.1.7, CMake 3.31.10, Ninja 1.13.0.git.kitware.jobserver-pipe-1, `-O1 -DNDEBUG`, and one compiler job. The compiler, CMake and Ninja executable hashes are preserved in [local-toolchain.json](local-toolchain.json).

The latest [raw build receipt](local-clang-campaign5-build-receipt.json) binds all compiled adapter inputs, original host/dependency commits, exact configure options, actual configured dependency-selection policy, resulting executable SHA-256, and the complete 237-file adjacent resource payload. The [commit binding](local-clang-campaign5-binding.json) verifies every compiled adapter input against the committed blob in infrastructure snapshot `908215dea7a91f42fcee6fdedc298b58b16c5e4f`. This is a local host-builder receipt, not a fabricated common-runner campaign receipt. Earlier accepted receipts remain unchanged for their own revisions.

Executable SHA-256: `3938f5b0d07f1077e61bbcd711e833963666ef481bcf5d587c9fa0b36edf2ae8`.

| Compiled input | SHA-256 |
|---|---|
| `upstream.patch` | `7e915ce19ba1e061f0d26ce7f3cb333ca9228deb7185bdd39e2fe5a107b148a5` |
| `MHACQualification.h` | `4ccafaa2988c6e2f5fed931b470451e78c81c0d5fc6cba538b85ae6e5990a44e` |
| `MHACQualification.cpp` | `1099dc9236f8a5a2995cf76e46ae6d804629e2d22d3056c7d3482cbde48929fb` |
| `build.py` | `d44a73de446dcbc89874824d9244270672b255621c308dc1e4d4b02c5ef0f40b` |

The [campaign-5 build log](local-clang-campaign5-build.log) shows the current qualification source and native application units compiling and linking. The preceding [campaign-4 receipt](local-clang-campaign4-build-receipt.json) and [binding](local-clang-campaign4-binding.json) remain unchanged. The earlier [final-before-policy build log](local-clang-final-build.log) and [receipt](local-clang-final-build-receipt.json) remain historical evidence. The preceding [keyboard revision build log](local-clang-keyboard-build.log) and [receipt](local-clang-keyboard-build-receipt.json) preserve the earlier successful revision. Existing upstream integer-to-float conversion warnings remain visible; no DSP implementation was changed to silence them.

The supported native `--version` command exited zero in a bounded process, printing Bespoke 1.3.0: [current process receipt](local-campaign5-version-smoke.json), [stdout log](local-campaign5-version-smoke.log). It used the campaign-5 binary and isolated environment with no display. It proves command startup and dynamic linking only.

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

The initial long Clang build completed while adapter source was being reviewed. Its original raw receipt was rejected as non-authoritative because source changed during compilation. The accepted final builds recopied and compiled the final source. `build.py` now snapshots inputs and rejects changed adapter files or copied sources during a build, preventing that discrepancy from becoming accepted provenance.

## Hosted Linux startup witness

Campaign 4 also produced an actual hosted Linux application-initialization witness in run `46279982341`, evidence artifact `15318137510`. The instrumented native executable initialized its real graphical and modular application surfaces under Xvfb, observed OpenGL `4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5` with `llvmpipe (LLVM 20.1.2, 256 bits)`, and then returned the exact deliberate `missing or non-VST3 distribution bundle` refusal. The process terminated with exit 2 in 1.767 seconds.

The [startup probe](../evidence/campaign-004/bespoke-linux/startup/startup-probe.json) marks this diagnostic PASS while retaining the native [adapter failure](../evidence/campaign-004/bespoke-linux/startup/adapter.json). It explicitly gives no module-qualification, negative-control or milestone-completion credit: no MHAC artifact was consumed, no successful plugin-hosting baseline existed, and identity/audio/state/editor checks did not execute. This confirms that Linux CI can reach the real application seam despite the local executor's X socket restriction. Generated isolated-profile defaults, including upstream demo projects and samples, are excluded from the selected evidence and are not presented as MHAC audition deliverables.

## Windows preprocessing correction

Campaign 3 is run `46277624655`, job `141392347010`, evidence artifact `15316402848`, artifact SHA-256 `4173ed960cf61633d330bd6449da1ce2eb0506ad9cab91482c84e62da19d6e92`. The compiler command explicitly sets `BESPOKE_PYTHON_SUPPORT=0` and does not select the conforming preprocessor. This led to a targeted hypothesis that opting into conforming preprocessing might resolve the failure.

Microsoft documents [`/Zc:preprocessor`](https://learn.microsoft.com/en-us/cpp/build/reference/zc-preprocessor?view=msvc-170) as the token-based conforming preprocessor and describes the distinction from traditional behavior in its [preprocessor overview](https://learn.microsoft.com/en-us/cpp/preprocessor/preprocessor-experimental-overview?view=msvc-170). The candidate added this flag only to MSVC C++ compilation of the opt-in Bespoke target.

**Campaign 4 disproved that flag-only correction.** Run `46279982341`, job `141399722451`, artifact `15317617795` (archive SHA-256 `95d22197b888a98075b800c43924ebca193928c27b78ca1074b9345b57b48f68`) produced the same `CodeEntry.cpp(655)` C1021. The [retained compiler log](campaign4-windows-build.log) explicitly contains `/Zc:preprocessor`, `/utf-8`, `/bigobj` and disabled Python support in the failing command. The previous receipt remains unchanged as historical evidence; it is not evidence of a successful correction.

At the pinned source, [`CodeEntry::OnPythonInit`](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/CodeEntry.cpp) contains a multiline C++ raw string holding Python inside the disabled Python-support condition. The only directive-shaped Python comment in that literal is `#else:`; the next line begins `# defined.append`. The observed failure is consistent with MSVC treating the raw-text `#else:` as a conditional directive while skipping that region and then parsing the following Python comment as an invalid preprocessor directive.

The successor correction changes only that Python comment to `# alternative branch intentionally disabled:`. No executable Python, C++ or DSP behavior changes. An [AST-equivalence check](codeentry-comment-correction.json) confirms that the original and corrected Python literals parse to identical syntax trees. The corrected application compiles locally with Clang: [exact-input build receipt](local-clang-campaign5-build-receipt.json), [build log](local-clang-campaign5-build.log). Its native `--version` invocation also exits zero: [bounded receipt](local-campaign5-version-smoke.json), [stdout](local-campaign5-version-smoke.log). These observations add Linux compilation and startup evidence only; the actual successor Windows campaign must establish whether the MSVC failure is resolved.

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
