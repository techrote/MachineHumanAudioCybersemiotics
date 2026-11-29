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
on `99f6f3a47ff976f34ec5f17659ecc44c96b68d40`; any conforming-preprocessor
correction requires a later actual Windows build before it is credited.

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
a deliberately strong state test. Source inspection identified a potential
controller/processor queue issue in the frozen plugins: controller changes may
not yet be represented by the processor state snapshot. A real failure of that
test must be retained. The adapter must not silently render, reset or reapply
requested parameters merely to turn the state comparison green.

Single-plugin cases, even if they pass, do not establish serial/parallel chains,
multiple instances, broad channel layouts, latency compensation, bypass, all
tail/release semantics, arbitrary malformed-state resilience or stock scanner
isolation. Bespoke's bounded malformed-layout JSON case does not establish that
all attacker-controlled native string lengths are safe. These gaps retain HOLD
and define successor work; they are not collapsed into aggregate PASS.
