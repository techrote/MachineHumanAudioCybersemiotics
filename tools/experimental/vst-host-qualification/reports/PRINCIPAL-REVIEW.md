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

## Pre-campaign 007 review: source-built graphics and read-only reuse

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
deletion rights. At this source-review checkpoint, actual workflow invocation
and the Windows graphics build still required execution. Their subsequent
outcomes are recorded below.

## Actual campaign 007: repeated Element slice and precise Windows provider failure

[Run 46289075343](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46289075343)
tested implementation `1f8418b074e70e0f26278789d109d5e9aa6272e6`,
tree `c9a383f2c95a6a5c751a67001cd53b29001742f3`. The actual relative
reusable call expanded all four host/platform lanes. Their job logs contain
only Actions, Contents and Metadata read permissions, and each executed
42 common tests plus seven provider tests successfully with zero skips.
The evaluated reusable workflow at merge SHA
`1f14ec09c6b0a7bac8cb9453af1ea5a297814f45` has the same bytes as the
reviewed head workflow, SHA-256
`998493919999ebb3fe02bc20368af743d8cf143a1d78a519065e5394698664f3`.

| Lane | Actual result |
|---|---|
| Element / Windows | Native build PASS. Both active-state cases and their eight deliberate controls PASS again. Both original stopped-state cases remain FAIL. |
| Element / Linux | Native build PASS and bounded missing-path preflight PASS. The preflight refuses the absent path before constructing Element Context; it is not an engine or plugin witness. Actual module campaign BLOCKED without a pinned Linux input. |
| Bespoke / Linux | Native build PASS; actual OpenGL/NanoVG/ModularSynth startup and intended missing-module refusal PASS. Module campaign BLOCKED without a pinned Linux input. |
| Bespoke / Windows | Native Bespoke links at 443/443. The combined host/provider build FAILS during Mesa setup. Startup and plugin cases are not executed. |

The separate [Element campaign-007 review](element/CAMPAIGN-007-WINDOWS-REVIEW.md)
and [byte audit](evidence/campaign-007/element-windows-independent-audit.json)
retain exact case and artifact identities. All 16 save, restore and negative
nonces are distinct. The active-state native parameters, topology, explicit
silent setup, primary native callback counts and intended refusal diagnostics
agree. Independent decoding of the actual primary WAV samples gives exact
save/restore equality and reproduces the complete campaign-006 WAV hashes.
Final native project bytes match the hashes observed by each phase; component
state is inspected through the real host-written inspection data without
inventing a complete independent parser for every Element serialization field.

Bespoke/Linux observes OpenGL
`4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5`,
renderer `llvmpipe (LLVM 20.1.2, 256 bits)`, vendor Mesa.
Its approximately 2.32-second missing-module diagnostic consumes no MHAC
distribution and earns no application-level negative-control qualification.

The exact Windows provider cause is recorded in
[the separate diagnosis](bespoke/campaign7-windows-linker-selection-failure.json).
Although CMake completed the Bespoke executable with MSVC, the provider
independently searched PATH for `link.exe` and explicitly bound Git's GNU
file-link utility in Meson's native file. Mesa rejects it before compiling.
The original host-build log is 65,381 bytes, SHA-256
`7f84fb8fac80048999eeb8811ea4c31e062f0046c0729ca87e4672dd1b91c5da`.
This is a build-tool selection failure, not an attempted Mesa runtime result.

### Independent evidence recovery after the local executor outage

The shared local executor disconnected during evidence collection. A separate
ordinary read-only GitHub Actions inspector, implementation
`264420a7a3664ec2294ad32181b27f157ec49fed`,
[run 46292163450](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163450),
downloaded and authenticated all four original evidence ZIPs. It verified
run/head/tree, artifact ID/name/size/digest, safe archive member identities,
complete CRC reads, actual job permissions/test totals and evaluated workflow
bytes. It did not extract or execute artifact contents.

A separately developed Element auditor reads actual WAV samples, native
component-state observations, parameters, routing and negative reports without
importing the qualification validator. The principal agent reviewed both
implementations, matched their embedded case definitions and frozen WAV
baselines to published source/evidence, and read the resulting full audit.
The inspector's consistency PASS does not change any hosting FAIL or BLOCKED.

The [origin record](evidence/campaign-007/ORIGIN.json) identifies each original
archive and preserved member. The inspector emitted 77 bounded JSON records:
71 raw text records, four lane findings, the independent Element audit and its
summary. The principal agent published the 71 original text/JSON/XML/log files,
totaling 1,357,378 bytes, only after every returned Git blob ID matched the
original-byte ID calculated in the CI audit. Windows CRLF bytes remain intact.
Parsed summary/audit JSON files are separately labelled derived materializations.
Campaign-007 WAV, PNG and native project binaries remain in the exact original
CI artifacts; the earlier campaign-006 binary collection is already in the
repository. Actions retention is finite.

Publishing the inspector also caused an unintended full-host repeat,
[46292163362](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163362),
which completed failure. PR path filters had matched the accumulated branch
diff even though the campaign request had not changed in that push. The run is
identified as an unrequested duplicate, with no additional qualification claim.

## Campaign 008: reviewed correction and actual admission

The next tested candidate is
`bcb255c7ae1ad5a862f35d6ed60459a70fd80ed8`,
tree `730cad9a5ccb6dbc95631d734b25063dd16b2a88`,
[run 46294286126](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46294286126).
Its narrow provider correction resolves `link.exe`, `lib.exe` and
`dumpbin.exe` beside the actual selected MSVC `cl.exe`, hashes each,
prepends that compiler directory and refuses a missing companion instead of
falling back to another PATH entry. Two new regressions exercise the observed
GNU-tool shadow and missing-companion cases. Source, lock, native host
implementation, original fixture bytes and MHAC binaries remain unchanged.
The actual Windows combined host/provider build subsequently failed before startup; all 42 common and nine provider tests passed. The completed authenticated inspection below establishes that Mesa setup succeeded, then the provider rejected its legitimate MASM compiler inventory. Both Linux host builds/startup diagnostics completed successfully but their immutable campaign-008 request still has no admitted module input. Element/Windows completed with aggregate FAIL; the independent per-case audit confirms both original stopped failures and both separately declared active-state passes.

The new prior-head admission helper validates the principal repository and
literal checkout head, reads bounded regular Git trees through read-only API
requests, and compares only fixed watched blob IDs at the actual synchronize
event's before/head. Missing or malformed prior-head evidence fails closed.
The workflow launches expensive work only on a literal admitted output.

The principal agent read the completed host admission job
`141444619829`: ten regressions executed and passed with zero skips;
the actual comparison was `264420a7…` to `bcb255c7…`;
14 read-only API requests identified changes only in the campaign request and
host wrapper. The resulting RUN decision expanded exactly four host lanes.
The [decoded log and derived decision](evidence/campaign-008/admission/)
preserve that witness. The later unchanged-input push at `ef14ad7e…` demonstrated actual SKIP in
run `46296768322`, job `141452413595`: ten regressions passed, all three
watched blob IDs were unchanged, and no native host matrix expanded. The
decision and original job log are preserved in the same evidence directory.

The generalized inspector/auditor also executed successfully at candidate008
in [run 46294286118](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46294286118).
Its unchanged request still targeted exact campaign007, sequence7 and test
counts[42,7]. All 71 repeated raw records matched their original byte identities,
the separate Element audit again passed, and the original case/lane outcomes
remained unchanged. This is backward-compatibility evidence for the inspector,
not another hosted plugin campaign.

## Completed campaign 008 evidence and campaign 009 admission

The corrected [campaign-008 inspection](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303091)
ran at implementation `1bb01ff70aad3fd08aaebcd3379be2529982da35`, inspecting
the original `bcb255c7…` target. It authenticated all four original ZIPs and
job logs, passed ten admission plus seven cache-boundary tests, and completed
the independent Element audit of 67 members and 16 distinct native invocations.
The original stopped cases remain FAIL. Both active cases repeat the exact
campaign-006 primary WAV hashes, zero save/restore sample differences,
pre-callback parameter observations, declared silent setup and eight specific
refusals. This is evidence-consistency PASS with actual hosting FAIL/HOLD.
The [Element review](element/CAMPAIGN-008-WINDOWS-REVIEW.md) and
[orchestration review](ORCHESTRATION-CAMPAIGN008-REVIEW.md) retain the details.

The first reader had stopped before the Element case audit because it required
a second standalone adapter receipt on genuine cache hits. The complete
historical adapter receipt was already in the authenticated `host-build.json`.
The correction accepts only an explicitly bound merged-cache representation:
exact original executable, adapter/source/override hashes, bare cache digest,
six clean pinned checkouts and the actual retained successful build process.
Independent review corrected a prefixed-cache-label assumption and a missing
historical-process-object check before publication. No synthetic raw receipt
or general missing-provenance exception was introduced.

The principal agent read the corrected output and prepared 69 original
text/JSON/XML/log files totaling 1,354,491 bytes. Every returned Git blob ID
matches the original-byte identity computed by the authenticated inspector;
the 21 files preserved after the first reader attempt are unchanged, and 48
additional files supply the completed Element case audit. Original CRLF bytes
are preserved. The [origin index](evidence/campaign-008/ORIGIN.json) distinguishes
raw member/job-log bytes from derived audit JSON. Original binary specimens
remain in the exact host artifacts. The failed first inspection remains in
[INSPECTION-001.json](evidence/campaign-008/INSPECTION-001.json).

Actual Windows campaign 008 resolved the correct compiler-adjacent Microsoft
linker and completed Mesa setup. It then rejected an actual `c/cpp/masm`
inventory because the provider expected only `c/cpp`. Pinned Meson 1.9.1
selects `ml64` for x64 MASM through PATH. The campaign-009 correction therefore
binds and hashes compiler-adjacent `ml64.exe`, forces that directory first,
and verifies both build/host compiler and linker inventories. Two added
regressions make eleven provider tests. Source/lock options were preserved;
actual Mesa compilation and graphics/runtime qualification still require
their own execution evidence.

Campaign 009 is the exact implementation
`1bb01ff70aad3fd08aaebcd3379be2529982da35`,
tree `a6e210aee713ad436eb1d22067fe7cbd0e6cfdc0`,
[run 46299303099](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303099).
Its actual admission used the real `ef14ad7e…` to `1bb01ff7…` synchronize event,
ten passing admission tests and fourteen read-only API requests. Only the
campaign request and main reusable workflow changed; exactly four native jobs
expanded. The evaluated reusable-workflow merge commit
`8beffa299fc6e6d0040977e6bcfb72dfd18e4c6a` contains the same reviewed workflow
Git blob `540e3d75c7d12b93f46fb87dbc3d81272a516e4d` as the implementation.

The new input is one exact POLYPHONEME case per platform from the held #837
M3 package. The principal agent independently read the completed
[package intake](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46296768376)
and verified that all 36 raw receipts in the successful repeat
[46299303085](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303085)
are identical in content, length, SHA-256 and Git identity. Both original ZIPs,
all 91 Linux and 95 Windows payload entries, exact source/tree/producer,
CIDs, resource bytes and native architectures were authenticated before
the fixtures were added. This admits an infrastructure witness under HOLD;
it does not promote either package. LOGOS/ARTICULUM delivery holds remain open.

The custom-editor source correction in both adapters is deliberately narrow.
Actual wrapper creation/show/focus/repaint/close is recorded, but JUCE keeps the
native `IPlugView::attached` result private. Visibility cannot establish
attachment. Native attachment and plugin-owned authoring interaction stay
BLOCKED; actual generic control interactions retain their separate observations.

The separate campaign-009 Element auditor leaves the campaign-007/008 auditor
unchanged. Specialist and principal reviews cross-checked its exact default
FV01/PP01/PH02 state parser and source-derived phrases; tightened zero/one
counters against boolean substitution; and bound runtime module paths through
acquisition to the exact case extraction tree, binary, archives, moduleinfo,
successful live producer and HOLD scope. Its nine synthetic boundary tests
remain an execution gate. See [source review](element/CAMPAIGN-009-AUDITOR-SOURCE-REVIEW.md).

At this checkpoint, actual campaign-009 Element/Linux, Element/Windows and
Bespoke/Linux jobs have completed with failure conclusions, while
Bespoke/Windows is still building. Element/Linux's build and startup diagnostic
passed; its inner module-case failure requires authenticated archive inspection.
Element/Windows's aggregate failure alone cannot establish the new case outcome
because the two original stopped cases remain in its request. No new
POLYPHONEME or Bespoke hosting PASS is inferred here.

## Findings that remain qualification boundaries

The initial Windows fixtures are infrastructure witnesses from a frozen
programme on HOLD. LOGOS and ARTICULUM remain excluded until their corrected
distribution lane supplies eligible exact-source artifacts. A missing Linux
artifact cannot be replaced by a locally compiled plugin or a Windows module.

The native generic editor is a real host parameter surface. It is not a
custom editor supplied by the frozen Golden Receipt/Freeze Socket plugins,
which do not implement `createView`. POLYPHONEME has an advertised custom view;
its native attachment and authored-control interaction retain separate BLOCKED
observations rather than inheriting the generic-editor result.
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
