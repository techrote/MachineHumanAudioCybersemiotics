# Bespoke build evidence and independent review — 2026-11-29

**Disposition: Draft/HOLD.** The local Linux host compiles and its supported `--version` command starts successfully. Local graphical application qualification is BLOCKED by the executor's Unix-socket restriction. No authentic MHAC module, generated MHAC `.bsk`, audio render, custom editor, stock application or owner listening acceptance is claimed by this local evidence.

## Exact local candidate

The pinned Bespoke source is `e5195c38fdb2a7de5372a5e6d86fc63a0e433450`, original tree `507d53c3a9be38ac6eb246434f8a58feaa76b035`, with JUCE 7.0.12 at `4f43011b96eb0636104cb3e433894cda98243626`. The final build uses Clang 19.1.7, CMake 3.31.10, Ninja 1.13.0.git.kitware.jobserver-pipe-1, `-O1 -DNDEBUG`, and one compiler job. The compiler, CMake and Ninja executable hashes are preserved in [local-toolchain.json](local-toolchain.json).

The final [raw build receipt](local-clang-final-build-receipt.json) binds all compiled adapter inputs, original host/dependency commits, exact configure options, resulting executable SHA-256, and the complete 237-file adjacent resource payload. It was produced from worktree changes after infrastructure snapshot `99f6f3a47ff976f34ec5f17659ecc44c96b68d40`; the compiled input hashes identify those changes independently of a later Git implementation commit. The principal handover must map them to its published implementation SHA. This is a local host-builder receipt, not a fabricated common-runner campaign receipt.

Executable SHA-256: `2518f0d04fd91ad1418d17eb4843c3945b8d269c28b430bcc0a90cac018f1861`.

| Compiled input | SHA-256 |
|---|---|
| `upstream.patch` | `933ec6f37757529e12d6fe401ea2d759ed9e1d47ae53583135aeb37cb1fe3534` |
| `MHACQualification.h` | `4ccafaa2988c6e2f5fed931b470451e78c81c0d5fc6cba538b85ae6e5990a44e` |
| `MHACQualification.cpp` | `ca0dbc146d6d44f3b6b1e346846d3e828ed3d45b987f42e0b261f21de7f846c6` |
| `build.py` | `92bd1323b3aed268397961be183a1ee343b2dd976d009a8252390d787d7d4b29` |

The [final build log](local-clang-final-build.log) shows the final qualification source and native application units compiling and linking. The preceding [keyboard revision build log](local-clang-keyboard-build.log) and [receipt](local-clang-keyboard-build-receipt.json) preserve the earlier successful revision. Existing upstream integer-to-float conversion warnings remain visible; no DSP implementation was changed to silence them.

The supported native `--version` command exited zero in a bounded process, printing Bespoke 1.3.0: [process receipt](local-version-smoke.json), [stdout log](local-version-smoke.log). It used the final binary and isolated environment with no display. It proves command startup and dynamic linking only.

## Retained adverse evidence

| Attempt | Observed outcome | Evidence |
|---|---|---|
| GCC 14.2, Release `-O3`, two jobs | `cc1plus` killed while compiling unchanged `ModularSynth.cpp`; consistent with measured local memory pressure. | [Log](bespoke-build-oom-2.log) |
| GCC 14.2, Release `-O3`, one job | `cc1plus` killed while compiling unchanged exprtk-heavy `ModulatorExpression.cpp`. | [Log](bespoke-build-oom-3.log) |
| GCC 14.2, Release `-O1`, one job | The same unchanged exprtk translation unit was killed. | [Log](bespoke-build-gcc-O1-oom.log) |
| Clang 19.1.7, Release `-O1`, one job | Full Bespoke application, exprtk unit and adapter linked successfully; final incremental changes also compiled. | [Final receipt](local-clang-final-build-receipt.json) |
| Local Xvfb | Cannot establish Unix-domain listening sockets; independent AF_UNIX creation returned EPERM. No alternative socket transport or permission workaround was attempted. | [Readiness BLOCKED](local-graphics-blocked.json), [server log](local-xvfb-blocked.log) |
| Windows campaign 3 | Actual MSVC 19.44 host build failed in upstream `CodeEntry.cpp(655)` with C1021 before plugin qualification. | [Failure receipt](campaign3-windows-failure.json), [compiler log](campaign3-windows-build.log) |

The initial long Clang build completed while adapter source was being reviewed. Its original raw receipt was rejected as non-authoritative because source changed during compilation. The accepted final builds recopied and compiled the final source. `build.py` now snapshots inputs and rejects changed adapter files or copied sources during a build, preventing that discrepancy from becoming accepted provenance.

## Windows preprocessing correction

Campaign 3 is run `46277624655`, job `141392347010`, evidence artifact `15316402848`, artifact SHA-256 `4173ed960cf61633d330bd6449da1ce2eb0506ad9cab91482c84e62da19d6e92`. The compiler command explicitly sets `BESPOKE_PYTHON_SUPPORT=0` and does not select the conforming preprocessor.

At the pinned source, [`CodeEntry::OnPythonInit`](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/CodeEntry.cpp) contains a multiline C++ raw string holding Python. That raw string is inside the excluded Python-support condition. Its Python `#else:` and `# defined.append` comments align with the observed C1021 failure. The diagnosis is that MSVC's traditional preprocessing misreads raw-string contents while skipping the conditional region.

Microsoft documents [`/Zc:preprocessor`](https://learn.microsoft.com/en-us/cpp/build/reference/zc-preprocessor?view=msvc-170) as the token-based conforming preprocessor and describes the distinction from traditional behavior in its [preprocessor overview](https://learn.microsoft.com/en-us/cpp/preprocessor/preprocessor-experimental-overview?view=msvc-170). The candidate adds this flag only to MSVC C++ compilation of the opt-in Bespoke target. The upstream Python string and DSP sources remain byte-unchanged. The Windows correction requires an actual successor CI result; Linux compilation cannot prove the MSVC fix.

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

The independent Element source review confirmed that native `GraphManager::setupNode` restores plugin state before deferred preparation, `savePluginStates` delegates to the real node serializer, `.els` uses the native Session codec, and the restore branch observes case values without reapplying settings. Its editor factory creates the editor belonging to the real node processor. The editor-ordering correction above removes a concrete state-test confound. These are source-reviewed properties, not substitutes for the actual hosted campaign.

## Native keyboard scope

The instrument project recipe now creates real `KeyboardDisplay` → note cable → `VSTPlugin` → audio output modules. It validates that the keyboard's native receiver list contains exactly the instantiated VSTPlugin. Deterministic notes call the existing scheduled `INoteSource::PlayNoteOutput(note, true)` API, preserving first-block note-off timing through the native `NoteOutput` queue/cable path. CC uses the native note-source forwarding method. Fixture event counts are dispatch evidence; a physical key-click witness is not claimed.

Keyboard UI input is disabled during rendering, while the saved native audition retains an enabled keyboard for owner exploration. This enhancement compiles locally. Its actual saved-project/audio behavior still needs the graphical CI application run. Native recipes alone are not represented as already generated audition projects.

## Remaining boundaries

Bespoke M0/M1 application qualification remains open until an admitted artifact executes in the actual host. The four-platform matrix and authentic artifact eligibility are tracked by the principal campaign report. Multi-plugin instrument/effect chains, parallel routing, multiple instances, modulation sources beyond this keyboard cable, non-stereo layouts, exact note/tail segments, latency/bypass behavior, semantic speech-editor changes, stock application opening and physical owner audition are separate successor work. No catalogue, mainline or release promotion is authorized by this evidence.
