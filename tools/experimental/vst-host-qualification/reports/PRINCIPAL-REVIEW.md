# Principal integration review

This is a software-engineering review of the Draft/HOLD candidate for
[#831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831),
performed on 29 November 2026. It is separate from human independent review,
catalogue admission, stock-application qualification and physical audition.
The three specialist workstreams cross-reviewed each other; the principal
agent reviewed their integration and independently audited the input archive.

## What was independently checked

The principal agent downloaded the original frozen #819 Windows Actions artifact,
verified both outer and inner archive hashes, checked all 402 declared payload
hashes and all 16 binary hashes, and compared all 32 processor/controller CID
literals with the frozen catalogue. See [initial reconciliation](RECONCILIATION-20261129.md).
This establishes byte identity and admission provenance, not runtime identity.

Source review followed actual application paths: Element's plugin manager,
`GraphManager`, `AudioProcessorNode`, native render operations and `Session`;
Bespoke's `VSTPlugin`, native module/cable layout and `ModularSynth` callbacks.
Both use JUCE. Their source-linked characterizations and limits are in the
[Element](../adapters/element/README.md) and [Bespoke](../adapters/bespoke/README.md)
adapter documents.

The first real hosted campaign is
[46275397425](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46275397425),
on infrastructure `4fd6e0ffef26a8664c86d12f52f925e62bafd1db`.
Both Linux host builds passed. Actual Linux MHAC hosting was BLOCKED for lack of
an eligible Linux distribution; both Windows lanes failed before building on
an incorrect assumption that the runner supplied Boost. Unmodified Linux build
receipts, compiler logs and their origin/digest inventories are retained in
[campaign-001 evidence](evidence/campaign-001/).

## Material findings and corrections

| Finding | Consequence | Correction and evidence boundary |
|---|---|---|
| Scan metadata can describe an unloadable module. | A discovery-only result could be mistaken for hosting. | Require actual native instance, actual runtime CIDs, full parameter inventory, native callback counts and measured audio. The local foreign-platform test actually discovered class metadata, then failed instantiation. |
| Nonzero effect output could be bypassed input. | RMS alone would not prove that the plugin ran. | Observe the exact instance's native callback, require exact calls/frames and enabled, unmuted, unbypassed processing. Actual specimens are recomputed by the runner. |
| An unrelated failure can occur at a negative control's intended stage. | A disk, settings or display failure could falsely satisfy a refusal control. | Match explicit source-derived refusal diagnostics as well as fresh nonce, nonzero exit, intended stage and prerequisite checks. Four principal-agent regressions reject unrelated/substrung/incorrect refusals. |
| Optional editor controls initially ran before the core render/state observations. | Editing a control could reset hidden state identically in both processes and conceal restoration defects. | Move editor interaction after native save and all parameter/audio baseline observations. Retain editor results separately. |
| Fresh processes initially shared settings/cache roots. | State recovered from user settings might be misattributed to the native project. | Specialist review required separate phase and negative-control roots, sharing only the explicitly verified module and native project. |
| A restore report could point at the save WAV. | Comparing one specimen with itself would falsely establish deterministic restoration. | Restrict each phase's specimen to its own output directory and compare actual bytes/samples independently. |
| Native project bytes were not originally checked for restore-time mutation. | A rewritten project could be presented as the original saved state. | Hash native projects after both phases and require equality. |
| Windows Job Object close killed a timed-out process with exit code zero. | The containment regression exposed misleading exit semantics. | Call `TerminateJobObject` with exit 124 on timeout, retain `timed_out`, and preserve kill-on-close cleanup for normal parent termination. Actual Windows tests subsequently passed in campaign 003. |
| A Windows path test compared resolved long paths with an unresolved short alias. | Correct isolation failed a platform-specific assertion. | Resolve both containment operands; retain strict containment and credential-removal checks. |
| Element settings use native Windows profile APIs before settings reassignment. | Environment variables alone would not isolate early application files. | Compile a narrowly scoped generated `DataPath` copy using the required qualification root; stock application source remains unchanged. |
| Git line-ending normalization could alter the Bespoke upstream patch. | Windows patch application could differ from reviewed bytes. | Preserve the mixed upstream context exactly with a scoped `upstream.patch -text` attribute and raw-byte publication. |
| A successful host build cache was saved only after the whole job succeeded. | Expected Linux BLOCKED cases discarded reusable host builds. | Save the verified build plus corresponding source before application qualification, using the complete exact cache key. |
| Reusable workflows could check out the caller's plugin commit as infrastructure. | Tested gate code and distribution source could be conflated. | Require a literal infrastructure SHA, fix the principal repository and record its actual commit/tree independently. |
| Build/runtime inputs extend beyond an executable hash. | Changed resources or source could escape a narrow cache receipt. | Include helper/build policy identity, complete Bespoke resource inventory, recursive source pins and corresponding-source verification. |
| Original flags understated binaries retained by build caches. | Licensing/provenance reporting could be misleading. | Distinguish cached binaries from published binary delivery, and preserve full corresponding build source/notices with the cache. No binary-only modified-host artifact is published. |
| JUCE runtime descriptions can name the VST3 bundle's exact inner module binary. | A valid native instance failed a bundle-path-only identity assertion. | Accept only the exact declared bundle or exact declared binary, retaining the raw observed path and its kind. Parent, prefix, sibling and arbitrary descendant paths remain invalid. Campaign 004 reached real processing after this correction. |
| Evidence checkout could normalize Windows JSON/XML/log line endings. | Retained bytes would no longer match their recorded artifact hashes. | Preserve raw downloaded evidence with a scoped `reports/evidence/.gitattributes`; publish and audit original bytes, including native project/audio/editor files. |
| Bespoke's adjacent Franklin Gothic fonts lack an identified redistribution grant in this mission's inventory. | Publishing reusable binary caches required unresolved licensing evidence. | Hold Bespoke cache publication, continue owner-local source builds, and retire only this mission's two exact earlier cache IDs. Actual campaign 005 before/delete/after receipts verify removal and preservation of Element caches. This is an evidence gap, not an allegation about upstream rights. |
| Bespoke wrote an initial BLOCKED receipt, then crashed with Windows exit `0xC0000005`. | The case summary inherited BLOCKED even though the process crashed. | Preserve the original receipt and classify any exit outside the adapter's normal protocol as FAIL. The new regression reproduces the actual exit and also preserves legitimate Bespoke exit-2 BLOCKED behavior. Startup diagnostics already classified the original crash correctly. |

Corrections implemented after a campaign are not retroactively attributed to
that campaign. The final campaign matrix must identify its exact implementation
commit and preserve earlier failures. Local synthetic checks validate the
orchestrator; they do not execute substitute MHAC plugins or qualify a host.

## Preserved adverse observations

Element's actual foreign-platform diagnostic originally reached its native
asynchronous error dialog and crashed without a display. The opt-in target now
suppresses that modal path in a generated `GraphManager` copy and reports the
same failed load without changing stock behavior. The before/after failure,
raw executable/build receipts, compiler-memory failure and Xvfb socket denial
are preserved under [element-local-20261129](element-local-20261129/).

The local environment denied the AF_UNIX sockets needed by Xvfb. No alternative
transport was used to evade that restriction. Linux local graphical evidence
is BLOCKED. Hosted CI uses its own normal Xvfb environment.

Bespoke's first Windows compile reached an upstream embedded Python raw string
under the deliberately disabled Python option. Traditional MSVC preprocessing
misread a Python comment as a preprocessor directive (`CodeEntry.cpp:655`, C1021).
The original failure belongs to
[campaign 46277624655](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46277624655)
on `99f6f3a47ff976f34ec5f17659ecc44c96b68d40`. Campaign 004 proved that
`/Zc:preprocessor` alone did not correct it. Campaign 005 therefore changes only
the embedded Python comment `#else:` to non-directive wording; the embedded
Python AST is unchanged. The full failed flag-only hypothesis remains in the
Bespoke review and compiler log. Campaign 005's actual Windows MSVC build passed
after this correction.

That build success did not establish application hosting. The startup probe and
both native SAVE launches exited `3221225477` (`0xC0000005`, access violation)
in 0.766, 0.422 and 0.407 seconds respectively, before a native startup/graphics
receipt. No plugin was qualified. The original logs were empty and do not
establish a graphics cause. Unmodified compiler, startup and case evidence is
retained in [campaign-005 Bespoke Windows evidence](evidence/campaign-005/bespoke-windows/).
The candidate adds opt-in startup breadcrumbs/exception evidence to locate the
actual boundary; a possible software-rendering dependency is not presented as
a proven remedy.

## Actual Element Windows processing and stopped-state failure

[Campaign 004](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46279982341)
on `788efad88aa16aa5a325c426a811249ebc7f8263` built Element and executed both
authentic frozen distributions. Both SAVE phases passed actual runtime processor
and controller CIDs, all parameter IDs/names, native topology, 375 actual plugin
callbacks covering 96,000 stereo frames at 48 kHz, finite signal bounds,
parameter changes, native `.els` serialization and the actual generic editor's
slider callback. The plugins expose no custom editor, which remains SKIP.

The principal agent inspected the native editor screenshots and all adapter
reports. The orchestration specialist independently recomputed both actual
WAV files and matched their hashes, frame counts, RMS and peaks to the receipts.
Golden Receipt RMS is `0.006726826942893022`, peak `0.03938128426671028`;
Freeze Socket RMS is `0.0621681984595399`, peak `0.10000000149011612`.
Both immutable `.els` hashes match the native SAVE receipts. Original selected
bytes, including the projects and specimens, are preserved with provenance in
[campaign-004 Element evidence](evidence/campaign-004/element-windows/).

Both fresh RESTORE processes loaded the exact expected classes, then failed
`Configured/restored parameter value mismatch`. The native serialized component
state establishes why: Golden Receipt contains processor defaults
`[0, 0, 0.399999976, 0.5, 0.699999988]`, although its observed controller values
before saving were `[0, 0, 0.5, 0.5, 0.5]`. Freeze Socket likewise contains its
default component values rather than the declared edited values. Neither saved
VST3 blob includes controller state. Exact frozen source confirms that component
snapshots are published after processing parameter queues; the controllers do
not override `getState`. This identifies a stopped-before-first-callback
integration failure. It does not establish that every normal stock application
save fails or authorize changes to the frozen plugins.

[Campaign 005](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46282067556)
on `908215dea7a91f42fcee6fdedc298b58b16c5e4f` independently reproduced both
failures using a verified exact Element build cache. Its two primary WAV files
are byte-identical to campaign 004. Full case results correctly remain FAIL;
negative controls receive no credit from these failed round trips.

## Campaign 006: completed active-state vertical slice and observed graphics boundary

[Campaign 006](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46285046658)
tested implementation `5e8e907fdb40d266d6aa8dcb35472b42a50b8aad`.
Its original Windows stopped-state fixtures still FAIL. Their bytes and their
adverse native state remain unchanged. The two additive `-active-state` cases
explicitly declare one silent, no-MIDI 256-frame setup callback before native
save and before primary rendering in the fresh restore process. Restore checks
the saved parameters before that callback and never reapplies the requested
configuration. Setup specimens and actual callback/MIDI counters are separate
from the 375-callback, 96,000-frame primary specimens.

Both Element active-state cases PASS the full round trip: exact distribution
and runtime identity, complete parameter identities and values, native graph
and project restoration, actual processing, measured signal, exact sample
agreement between processes, immutable saved project, and generic-editor
interaction. Golden Receipt's primary RMS is `0.006726826942893022`, peak
`0.03938128426671028`; Freeze Socket's RMS is `0.06218820451246941`, peak
`0.10000000149011612`. Maximum save/restore sample delta is zero for each.
All eight deliberate controls pass through the correct structured refusals:
missing module, wrong class, malformed native state and no signal, for each
qualified active-state baseline. A crash, timeout or unrelated failure cannot
satisfy these controls. Custom plugin editors remain SKIP.

The Element specialist independently decoded the authentic native projects and
audited both state modes; the orchestration specialist independently checked
the complete invocation and control evidence. Raw original files, hashes and
reviews are preserved in [campaign-006](evidence/campaign-006/) and
[the Element review](element/CAMPAIGN-006-WINDOWS-REVIEW.md).
The [native audition collection](../projects/element/) contains the two genuine
saved `.els` files and the exact provenance needed to regenerate them at stable
owner-local plugin paths. A passing instrumented round trip is not a stock
application or human listening witness.

Both Linux hosts built and passed their specifically scoped startup probes;
actual MHAC module hosting remains BLOCKED by missing eligible Linux input.
Bespoke Windows built successfully and its new early receipt observed
`1.1.0 | GDI Generic | Microsoft Corporation`. It then reported BLOCKED before
NanoVG and plugin discovery because the real application requests desktop
OpenGL 3.2. The original Windows access violations from campaign 005 are still
FAIL; this later observation does not retrospectively prove their cause.

## Campaign 007 candidate review: source-built graphics and read-only reuse

The candidate supplies an opt-in Windows-only Mesa 26.2.8 WGL/softpipe source
build beside the isolated Bespoke executable. It does not modify system DLLs,
registry entries or plugin implementations. The exact source archive, five
Python wheels, generator archive, build options and ten omitted non-build
source links are locked. Unknown links, traversal, Windows aliases, case
collisions, special files and oversized extraction are refused. Meson downloads
are disabled. Compiler/linker paths and hashes, selected options/dependencies,
PE architecture/imports, source integrity, license inventory and the empty
release-archive Git stamp are verified and recorded.

Independent review by the Element and orchestration specialists corrected the
missing `synchronization` Windows SDK dependency allowlist entry, bounded venv
creation, and tightened compiler and version-stamp binding. A final review also
refused dangling destination DLL links and changed new copies to exclusive
creation. The principal agent read the complete provider and common integration
and reran all 42 common tests and seven provider tests successfully. These are extraction, provenance and
orchestration checks; they are not a Windows Mesa build or runtime witness.
The native application records actual loaded DLL paths. Common gates compare
them with the exact adjacent DLL receipts, rehash the files after execution,
require the observed Mesa version and softpipe renderer, and remove version
overrides from the child environment. Bespoke cache publication remains held.

The candidate also removes the completed one-time write-permission cache
cleanup job from the reusable workflow. A separate read-only PR caller invokes
the same-commit reusable workflow, passing the literal implementation SHA.
This avoids requiring a future read-only distribution caller to grant cache
deletion rights. Campaign 007 must independently demonstrate this actual
workflow invocation and the Windows graphics build before either is credited.

## Findings that remain qualification boundaries

The initial Windows fixtures are infrastructure witnesses from a frozen
programme on HOLD. LOGOS and ARTICULUM remain excluded until their corrected
distribution lane supplies eligible exact-source artifacts. A missing Linux
artifact cannot be replaced by a locally compiled plugin or a Windows module.

The native generic editor is a real host parameter surface. It is not a
custom editor supplied by these plugins, which do not implement `createView`.
Custom speech-editor text interaction and stopped speech-text persistence remain
separate unqualified witnesses.

Saving a nondefault parameter configuration while no audio callbacks occur is
a deliberately strong state test. The actual stopped-state failure above must
remain visible. The adapter must not silently render, reset or reapply requested
parameters merely to turn that comparison green. A separately named active-state
case must declare every setup callback and verify restored parameters before
any such callback. Campaign 006 now demonstrates that narrower case; its result
does not supersede the stopped case or claim full DSP-history continuation.

Single-plugin cases, even if they pass, do not establish serial/parallel chains,
multiple instances, broad channel layouts, latency compensation, bypass, all
tail/release semantics, arbitrary malformed-state resilience or stock scanner
isolation. Bespoke's bounded malformed-layout JSON case does not establish that
all attacker-controlled native string lengths are safe. These gaps retain HOLD
and define successor work; they are not collapsed into aggregate PASS.
