# Independent host orchestration and adapter cross-review

Review date: 29 November 2026. Disposition: **Draft/HOLD**.

Specialist C reviewed both host extensions and the common qualification path;
the Element specialist and principal agent independently reviewed common
orchestration. This records software cross-review among the mission workers,
not independent human acceptance. The reviewed published baseline was
`99f6f3a47ff976f34ec5f17659ecc44c96b68d40`; corrections described below are part
of the commit containing this report. The principal campaign report retains
authority over live per-platform outcomes.
Runtime evidence below identifies
`788efad88aa16aa5a325c426a811249ebc7f8263` (campaign 4),
`908215dea7a91f42fcee6fdedc298b58b16c5e4f` (campaign 5) and
`5e8e907fdb40d266d6aa8dcb35472b42a50b8aad` (campaign 6) separately.
Campaign 6 establishes the two narrower active-state cases in Element/Windows;
the original stopped-state failures remain. Campaign 7 subsequently validates the read-only reusable invocation and repeats
the Element result at `1f8418b074e70e0f26278789d109d5e9aa6272e6`.
Its Bespoke/Windows native executable links, but the source-built Mesa dependency
fails during setup because the provider selects Git's GNU `link.exe`. The
separately reviewed compiler-sibling resolution correction awaits a new actual
campaign. Subsequent edits do not change earlier evidence retroactively.

## Integration boundary inspected

| Host | Inspected application path | Meaning and boundary |
|---|---|---|
| Element | Pinned `Context`, `PluginManager`, `GraphManager`, `GraphNode::render`, native `Session` codec and `NodeEditorFactory`. | The console extension links the actual Element library used by its existing native tests. It is an instrumented Element engine witness; it does not establish that the stock standalone application was operated. |
| Bespoke | Pinned application startup, actual `VSTPlugin`, native patch targets, `ModularSynth::AudioIn/AudioOut`, `SaveState/LoadState`, and `VSTWindow`. | The opt-in application extension bypasses physical audio hardware and drives the real application pipeline. It still requires a functioning graphical/OpenGL application environment. |

Both extensions obtain full processor and controller CIDs from the instantiated
JUCE VST3 client, rather than copying the expected manifest CID or guessing it
from the binary. Runtime parameter IDs/names come from actual hosted parameters.
The source and recursive dependency pins are in
[`HOST-LOCK.json`](../HOST-LOCK.json); the adapter-specific architectural reports
are [`Element`](../adapters/element/README.md) and
[`Bespoke`](../adapters/bespoke/README.md).

The common runner independently reads the WAV samples, recomputes signal
measurements and checks the unchanged native project, loaded path, full parameter
identities, exact callback/frame count, graph evidence and fresh-process render.
It cannot infer musical correctness or complete plugin semantics from those
checks. A nonzero effect output alone would be weak evidence because an input
tone can survive a bypassed or disconnected plugin; the exact application-level
instance callback observer was added to close that specific gap.

## Findings and corrections

| Finding | Consequence before correction | Implemented correction and evidence |
|---|---|---|
| Shared settings between fresh processes | A plugin could recover parameter state from user preferences, independently of the saved native project. | Each save, restore and negative process receives a distinct isolated settings/cache root. Results record the roots. The synthetic orchestration regression writes a save-only settings sentinel and verifies that restore cannot see it. |
| Restore WAV confined only to the whole case | A restore report could point at the save WAV and pass sample comparison despite producing no new specimen. | Successful reports must name a WAV inside their own process phase. A synthetic end-to-end runner regression deliberately reuses the save WAV and requires preserved JSON/JUnit FAIL. |
| Malformed JSON container types | Valid JSON such as `[]` could raise `AttributeError` before producing structured evidence. | Manifest and report object/list shapes are checked before field access. Concrete array/scalar/nested-array regressions now raise `QualificationError`, rather than an uncaught attribute failure. |
| Host process surviving its parent | Timeout-only cleanup could allow a child to contaminate another phase. | POSIX process groups are always cleaned up. Windows creates a suspended process, assigns it to a kill-on-close Job Object, then resumes it. A deliberate background child must not leave its later sentinel. |
| Windows timeout exit was zero | Actual Windows campaign 2 exposed a job-close timeout receipt with `returncode == 0`. | Timeout now calls `TerminateJobObject` with exit code 124 before closing the job. The test continues to require both `timed_out` and an actual nonzero exit; it was not weakened to accept success. Campaign 4's actual Windows test run passed this correction. |
| Windows short/long path spelling | The environment confinement test compared a resolved child with an unresolved temporary directory alias. | The test resolves both sides, retaining the same required containment relation. This corrects a path-representation assertion, not the isolation policy. |
| Native project regeneration during restore | An adapter might replace the saved project instead of restoring its original bytes. | The runner hashes the native file after each phase and requires equality. Both adapters save only during the save phase. |
| Windows runtime path identifies the inner binary | A real loaded instance could be rejected because JUCE names its exact VST3 binary while the request names its enclosing bundle. | Both adapters and the common checker accept only the verified bundle or its exact declared binary, retaining raw observed path and derived kind. The regression rejects sibling files, parent directories and suffix substitutions. No path-prefix acceptance was added. |
| UI edits before state/audio observation | Editing controls in both processes could reset hidden state and hide a restoration defect. | Adapter UI witnesses occur after the native state and audio observations. Generic parameter control interaction and custom-plugin editor lifecycle remain separately identified. |
| Archive/identity substitutions | A stale binary, aliased path, undeclared payload, malformed receipt or permissive ZIP extraction could produce a misleading result. | Exact producer/run/artifact/source/tree/archive/bundle identities, safe complete extraction and runtime CID/parameter comparisons are required. Adversarial tests cover traversal, Windows aliases, symlinks, collisions, expansion, missing/extra/tampered payload and stale reports. |
| Correct-stage but unrelated negative failure | An unrelated settings/output error could be credited as a missing-plugin or wrong-CID refusal. | A positive two-process baseline is a prerequisite. Negative results additionally require a fresh structured failure, nonzero process exit, intended stage and the exact source-derived refusal diagnostic. Four principal-agent regressions cover spoofed and unrelated reasons. |
| Untracked source and cached source drift | Matching Git HEAD/tree metadata alone does not exclude an untracked CMake-glob input or missing corresponding source beside a cached binary. | Actual cached source/dependency HEAD/tree and complete tracked diff are rechecked. All untracked files, including ignored files, are refused except the two exact Bespoke adapter copies. Temporary Git-repository regressions demonstrate rejection of untracked, ignored, staged and substituted adapter inputs. Element also retained a real owned-source contamination refusal. |
| Inherited Bespoke CMake dependency choices | A reused CMake cache could select a system dependency or another JUCE path despite correct vendored source pins. | Bespoke explicitly sets and verifies its system-dependency switches and JUCE location, plus qualification/hosting and proprietary-SDK policy. The actual configured values remain in its build receipt. |
| Bespoke runtime resource drift | An executable hash does not cover its adjacent resource tree. | The build verifies the complete copied resource inventory against pinned source; the common receipt verifier rehashes it before execution and cache reuse. |
| Initial Windows Boost assumption | The first campaign failed before building because the runner had no qualifying installed Boost headers; Bespoke was unnecessarily gated too. | Windows Element uses the exact official Boost 1.87.0 source archive/digest. Only headers and license are extracted for compilation, the full source archive is retained, and Bespoke skips this dependency. |
| Cache saving depended on final job success | A successful Linux host build followed by the truthful missing-distribution BLOCKED outcome was not cached. | Separate exact-key cache restore/save steps preserve a verified host build and corresponding source before plugin qualification. No approximate key fallback is used. |
| Reusable gate could check out caller plugin source | `workflow_call` could select a producer commit instead of the intended gate implementation. | A literal `infrastructure_sha` is mandatory for reusable invocation, checkout is fixed to the infrastructure repository, and the actual source/tree are recorded independently of plugin source provenance. |
| Startup crash inherited initial BLOCKED status | Campaign 5 Bespoke/Windows wrote its initial BLOCKED receipt and then exited with access violation `3221225477` (`0xC0000005`). The main case runner kept BLOCKED, although the separate startup probe correctly failed. | The runner now requires the adapter's exact normal exit code before accepting any reported status. An unexpected exit remains phase and aggregate FAIL, retaining the initial reported status separately. A focused synthetic regression covers the observed code, POSIX signal exit, another unexpected exit and the legitimate Bespoke BLOCKED exit 2. Deliberate negatives use the same exit check. |
| An implicit prelude could hide stopped-state loss | Processing before save can publish queued parameter changes that the frozen plugins otherwise omit from their stopped component state. Reapplying requested values after load could hide restoration failure. | Original stopped fixtures remain byte-identical and in the campaign. Separate active-state manifests explicitly request one silent native block; their checker requires restored parameters observed before any callback, exact absolute callback count 0→1, actual empty native MIDI input, a separate phase-local 256-frame WAV and exact operation order. Main rendering still requires 375 calls/96,000 frames and fresh-process sample comparison. |
| Completed maintenance still requested write permission in the reusable workflow | A caller granting only contents/actions read could encounter a permission-validation failure from the cleanup job's write request, even though qualification itself needs no such grant. | After actual legacy cache retirement, the one-time job was removed; helper, tests, historical workflow and original receipts remain. All active jobs now request read permissions only. GitHub documents that called workflows cannot elevate the caller token; no skipped-job exception or actual caller validation is assumed. |
| Software graphics could select an unrecorded DLL or advertise a false version | An adjacent or system graphics library, inherited Mesa override, or extra dependency could make a graphical result irreproducible. | The Windows Bespoke profile now binds the official Mesa source, generator and wheel lock; exact two-DLL hashes, AMD64 headers and adjacency; and actual native loaded paths plus context strings. Runtime version overrides are removed and only the exact softpipe driver choice is allowed. Synthetic tests reject missing, extra, changed, outside-root and system DLLs and false driver/version witnesses. Actual Windows validation remains pending. |
| Mesa's SDK dependency was absent from the initial allowlist | The pinned source always requests the Windows SDK `synchronization` import library at its default minimum Windows 8 setting, so the initial introspection policy would refuse the intended build. | Both host specialists independently inspected the pinned source; the provider now permits that exact SDK import library separately from its system-DLL list. The provider also records effective MSVC search inputs and clears inherited compiler/linker flag overrides. No arbitrary dependency fallback was added. |

## Verification recorded by this workstream

The standard-library common suite passed **42 tests on Linux** after the fresh-root,
phase-WAV, malformed-container, cached-source, exact inner-binary path, scoped
cache-retirement, explicit active-state, abnormal-exit and bounded native crash
text preservation and exact software-graphics runtime corrections. A separate
seven-test Bespoke provider suite checks its actual archive, DLL-copy and PE parsing boundaries;
the workflow runs both suites on each platform. The tests use
explicitly synthetic files, temporary Git repositories and ordinary child
processes. They are evidence about the checker and process controls, not MHAC
application hosting. Run the same suite locally with:

```sh
python -m unittest discover -s tools/experimental/vst-host-qualification/tests -v
python -m unittest discover -s tools/experimental/vst-host-qualification/adapters/bespoke/tests -v
```

Acquisition of the authentic frozen #819 Windows package passed locally against
the independently obtained GitHub metadata and exact original artifact bytes.
The principal reconciliation records its
[producer and complete archive identities](RECONCILIATION-20261129.md).
That check verified package admission, payload hashes, moduleinfo and binary
architecture; it did not execute a Windows plugin on Linux.

The first real CI campaign retained successful host-build receipts for
[Element/Linux](evidence/campaign-001/element-linux/host-build.json) and
[Bespoke/Linux](evidence/campaign-001/bespoke-linux/host-build.json).
Their actual plugin campaigns remain
[Element BLOCKED](evidence/campaign-001/element-linux/campaign/campaign.json) and
[Bespoke BLOCKED](evidence/campaign-001/bespoke-linux/campaign/campaign.json)
because no eligible Linux distribution was admitted. Successful host builds
must not be summarized as successful MHAC hosting. Later campaign records may
establish additional evidence only at their stated implementation revisions.

## Independent inspection of actual campaign bytes

Specialist C independently downloaded and verified these GitHub evidence archives,
then read the actual audio samples and rehashed the saved native Element projects:

| Campaign | Exact implementation | Run / artifact | Evidence archive SHA-256 |
|---|---|---|---|
| 4, Element/Windows | `788efad88aa16aa5a325c426a811249ebc7f8263` | [46279982341](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46279982341) / `15317584837` | `15986f67867b47c001248f03b32a44841dd8a40404305abd9e636687a2029fc2` |
| 5, Element/Windows | `908215dea7a91f42fcee6fdedc298b58b16c5e4f` | [46282067556](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46282067556) / `15318711649` | `a05830d19701324b6488b713dceea7305f08bef2aa59d800d7f949941578b075` |

Both campaigns consumed the exact frozen #819 distribution from source
`df0175aa80487423d3dc9048e98b5de3c2bb1ad5`, tree
`0bcde274891e2f7c4b2e28ee795376e418866d96`, producer run `46157580690`, artifact
`15268920483`. Their save phases executed actual native processing and parameter
automation, saved native projects and interacted with the genuine generic host
parameter editor. Each main render contains exactly 375 actual callbacks and
96,000 frames. Independent measurements agreed with the receipts:

| Saved specimen | RMS | Peak | WAV SHA-256, identical in campaigns 4 and 5 |
|---|---:|---:|---|
| Golden Receipt | 0.006726826942893022 | 0.03938128426671028 | `910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024` |
| Freeze Socket | 0.0621681984595399 | 0.10000000149011612 | `a8fa096579219e1afd5cc88bb8ced2fc554346b77c2cae91bbd49da8f1f3e57a` |

Both fresh restores failed with `Configured/restored parameter value mismatch`
after successful discovery and runtime identity checks. The overall cases are
**FAIL**, and no deliberate negative control receives credit without a successful
positive round trip. Campaign 5 reproduced campaign 4's failure with a verified
Element cache hit; its executable SHA-256 was
`c0b5bc1431961ae22c64434254b3651eb4a5c90a0a1b65098ad1c6d94ed32e22`.
The preserved [campaign 4 evidence](evidence/campaign-004/element-windows/)
contains the actual native projects, audio, editor observations and failure
reports. The [separate component-state review](bespoke/element-stopped-state-independent-review.json)
connects the observed default parameter blobs to the frozen source. The new
active-state cases do not relabel these failures.

The original stopped manifests remain byte-identical to campaign 5:
Golden Receipt SHA-256
`f9e215ddbe475871a9f7c6806e27bd8524420c90af0713ecfd0712be8bee3d07` and
Freeze Socket SHA-256
`082c0cfb8ffe371da2bb645c6ead9c2df7f090a4acda3d03111e1a1423b565ad`.
Source review of both active-state implementations confirms that only save
applies requested parameters; restore verifies actual values before the declared
native callback. Continuous callback observers and render deltas keep setup and
primary evidence separate. Synthetic regressions reject parameter reapplication
order, a nonzero pre-callback count, extra callbacks, MIDI, reused or out-of-phase
specimens, and a hidden prelude in an original stopped case. Campaign 6's actual
results establish the narrower scenario as detailed below.

Read-only inspection of Bespoke's pinned startup clarified a diagnostic limit:
Release `ofLog` messages use a disabled `DBG` path, so an empty process log does
not prove that graphics initialization never began. The Windows native handler
writes `crash_YYYY-MM-DD_HH-MM.txt` beneath `BESPOKE_DATA_DIR`, which the workflow
correctly excludes as a whole profile. A narrowly bounded collector now preserves
only those regular text files after each process, with complete or explicitly
truncated-prefix SHA-256 receipts. Synthetic tests demonstrate filename scope,
link/special/binary refusal, byte/count limits and unchanged crash FAIL outcomes.
The actual campaign 6 Linux startup receipts report no matching native crash text;
no native stack is inferred from an empty collector result.

## Actual campaign 6 cross-check

The exact tested implementation is `5e8e907fdb40d266d6aa8dcb35472b42a50b8aad`,
tree `5b8f407e0cb9d09677d6ec65a4d6aa6afa702bab`, in
[run 46285046658](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46285046658).
Specialist C independently checked the raw Element/Windows evidence supplied by
specialist A and downloaded, verified and inspected both Linux lane archives.
The detailed [common decision audit](evidence/campaign-006/element-windows-common-review.json)
records the native project, phase specimen and invocation checks.

| Lane | Evidence artifact / archive SHA-256 | Observed result |
|---|---|---|
| Element/Windows | `15320312128` / `c71712b8fdc13ef8c6be5eec8ca94f93285a0c8bf24af85407dcb7cd6494c722` | Both explicit active-state cases PASS with equal fresh-process sample arrays and all eight intended negative refusals. Both original stopped cases FAIL at restored parameter verification. Overall campaign FAIL. |
| Element/Linux | `15319159298` / `f3f09417f28ab917428e86ae4baee5468c1f0bc1715d57bd7ca11fc9d5a755e1` | Actual host build PASS and bounded module-path preflight diagnostic PASS. Module qualification BLOCKED because no eligible Linux distribution was supplied. |
| Bespoke/Linux | `15319644648` / `aaa9cc251ccdcc809ce0580bcc01904365fda5296a9c1046261f9c95055b7b4d` | Actual host build PASS and native graphical/application startup diagnostic PASS. Module qualification BLOCKED because no eligible Linux distribution was supplied. |

The active Golden Receipt and Freeze Socket cases each preserve initial
parameters before any native callback, execute exactly one silent 256-frame
setup block in each fresh process, then execute 375 primary callbacks totaling
96,000 frames. Independent WAV decoding found a maximum save/restore sample
difference of exactly zero. Their primary RMS values are respectively
`0.006726826942893022` and `0.06218820451246941`; each save/restore native project
hash remains unchanged. All 16 save, restore and negative invocation nonces are
distinct. The negative reports contain their intended native refusal reasons,
normal Element exit 1 and matching invocation identities, rather than crashes,
timeouts or unrelated failures. Generic editor interaction is separately recorded;
custom-plugin editors, broad M1, stock-application operation and owner audition
remain unqualified.

The unchanged stopped cases still expose actual restored values: Golden Receipt
parameter 202 is `0.399999976` instead of the configured `0.5`; Freeze Socket
parameter 101 is `0.800000012` instead of `0.5`. The new explicit setup scenario
therefore supplies additional evidence without concealing the stopped-save defect.

The preserved [Element/Linux origin](evidence/campaign-006/element-linux/EVIDENCE-ORIGIN.json)
and [Bespoke/Linux origin](evidence/campaign-006/bespoke-linux/EVIDENCE-ORIGIN.json)
bind each artifact to its raw file hashes. Source pins, recursive dependency pins,
every build-helper byte and complete Linux package inventory digests agree with
the exact tested revision. Bespoke's real startup reached Mesa
`4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5`, renderer
`llvmpipe (LLVM 20.1.2, 256 bits)`, vendor Mesa, then returned the exact intended
missing-module refusal in about 3.22 seconds. These artifacts exclude complete
isolated profiles and contain no host executables or copied fonts. Neither
diagnostic consumes a plugin distribution or earns hosting/negative-control credit.

Bespoke/Windows campaign 6 separately observed the actual Microsoft `GDI Generic`
OpenGL `1.1.0` context and returned structured BLOCKED before NanoVG, as retained
in the [specialist's runtime report](bespoke/REVIEW-AND-BUILD-20261129.md).
This replaces speculation about the earlier access violation with a precise
facility witness; it does not establish that source-built software WGL will work.
The reviewed next-campaign provider builds official Mesa 26.2.8 locally, preserves
its sources and notices, and binds its exact loaded libraries and real context.
No system driver installation, graphics-version override, host-binary upload or
Bespoke binary-cache publication is introduced.


## Actual campaign 7 and authenticated evidence recovery

The exact implementation `1f8418b074e70e0f26278789d109d5e9aa6272e6`,
tree `c9a383f2c95a6a5c751a67001cd53b29001742f3`, ran through the real
relative reusable call in
[run 46289075343](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46289075343).
All four actual job logs record only Actions, Contents and Metadata read
permissions. The called workflow reference is
`1f14ec09c6b0a7bac8cb9453af1ea5a297814f45`; its bytes equal the reviewed
head workflow, SHA-256
`998493919999ebb3fe02bc20368af743d8cf143a1d78a519065e5394698664f3`.
This is a reusable invocation witness, not a successful four-lane plugin campaign.

The shared local executor disconnected during evidence collection. Instead of
inferring per-case outcomes from aggregate job status, a separate read-only
inspector at `264420a7a3664ec2294ad32181b27f157ec49fed` authenticated the
completed original jobs, artifact metadata, exact ZIP bytes and every member
CRC in
[inspection run 46292163450](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163450).
It neither extracted nor executed artifact content. Its sources are
[`inspect_artifacts.py`](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/264420a7a3664ec2294ad32181b27f157ec49fed/tools/experimental/vst-host-qualification/reporting/inspect_artifacts.py)
and the separately developed
[`audit_element.py`](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/264420a7a3664ec2294ad32181b27f157ec49fed/tools/experimental/vst-host-qualification/reporting/audit_element.py).

| Lane | Original artifact / authenticated ZIP SHA-256 | Actual result |
|---|---|---|
| Element/Windows | `15321762267` / `b99a56d5cf4907bcf2d10c3e891cb122013bc8f703aa8f82691223ee19f2ba4c` | Build PASS; both active-state cases PASS; both stopped cases FAIL; overall campaign FAIL. |
| Element/Linux | `15321841287` / `fc074c50f8fe7d32177e3d82ab18f1b2126bc685492ae59f00f8af0d36c55718` | Build PASS; missing-path preflight PASS before Element Context construction; module campaign BLOCKED without an eligible Linux distribution. |
| Bespoke/Linux | `15321169143` / `b203c5eaf7f5690d3a1b9c4a5af6e01cd19e2ce077aeabdb983b01eab9379673` | Build PASS; genuine graphical/application startup diagnostic PASS; module campaign BLOCKED without an eligible Linux distribution. |
| Bespoke/Windows | `15320984348` / `638bd22408eeee372c9e11a4ea9fabe83f0bef5c5374c2587363823f1e04812c` | Native Bespoke links at 443/443; the combined host/provider build FAILS during Mesa setup; no startup or module qualification follows. |

The independent Element audit records 67 accessed members, 16 distinct
invocations and zero consistency failures. Both active-state primary save/restore
sample arrays have maximum difference exactly zero and their full primary WAV
hashes reproduce campaign 6. The declared setup remains exactly one silent
256-frame native callback in each phase, with zero observed input MIDI and
restored parameters verified before any callback. All eight deliberate controls
produce their specific native refusal and normal Element exit 1. The original
stopped parameter failures remain unchanged. Actual saved native bytes were
hashed and compared with both phase receipts; full native component payloads
were inspected without claiming an invented complete Element serializer parser.
An audit-consistency PASS does not relabel the reported module campaign FAIL.

Bespoke/Linux actually reports OpenGL
`4.5 (Core Profile) Mesa 25.2.8-0ubuntu0.24.04.5`, renderer
`llvmpipe (LLVM 20.1.2, 256 bits)`, vendor Mesa. Its expected missing-module
diagnostic takes about 2.32 seconds. It consumes no MHAC artifact and receives
no negative-control qualification credit.

Every original lane ran 42 common tests and seven provider tests successfully,
with **zero skips**. In particular, both Windows logs explicitly record the
dangling-destination-symlink regression as executed and passing. This distinguishes
a successful test step from an assumption that every method ran.

The authenticated Bespoke/Windows build log is 65,381 bytes with SHA-256
`7f84fb8fac80048999eeb8811ea4c31e062f0046c0729ca87e4672dd1b91c5da`.
It records Mesa's refusal of
`C:/Program Files/Git/usr/bin/link.exe` as GNU's tool rather than MSVC's
linker. The original provider had explicitly obtained that path from PATH and
written it into Meson's native configuration. Source/wheel acquisition succeeded;
the failure is not evidence of an OpenGL runtime attempt. The reviewed correction
resolves and hashes `link.exe`, `lib.exe` and `dumpbin.exe` beside the
actual selected MSVC `cl.exe`, prepends that directory and refuses a missing
companion instead of falling back to Git's tool. Two additional provider
regressions model this exact shadowing and missing-companion case. Their next
Windows execution remains required.

The inspector emitted 77 valid, bounded JSON records with no parse failures:
71 byte-faithful raw text records, four lane findings, one independent Element
audit and one summary. Each raw text record carries original SHA-256, byte size
and Git blob SHA-1; output was enclosed by a fresh unpredictable GitHub
`stop-commands` token. The original authenticated ZIPs and complete raw inputs
remain in inspection artifact `15322078977`, whose API-declared archive
SHA-256 is
`217950a2dbdb44a7f1cecb5e8f1bef4d4a0748bebbc3289cd8502e9a6673830e`.
That latter hash is the service metadata for the new inspection artifact;
it is not presented as a locally downloaded rehash.

### Prior-head admission correction

Publishing the evidence-only inspector also triggered the original host wrapper
as [run 46292163362](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163362),
although the campaign request was unchanged. GitHub's
[documented PR path comparison](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#git-diff-comparisons)
uses the accumulated three-dot pull-request diff, which still contains the
request added earlier in this branch. That run is identified as an unintended
duplicate; it is not a separately requested campaign.

The prepared admission helper compares only fixed watched Git blob IDs at the
actual synchronize event's `before` and current `head`. It verifies the
immutable checkout and fixed repository, reads complete regular-file Git trees
using bounded read-only API calls, and fails closed if prior-head evidence is
missing or malformed. Both the host wrapper and evidence workflow preserve its
decision and run their expensive step only on the literal admitted output.
Ten pure regressions cover unchanged/changed/missing blobs, malformed event
heads, foreign repositories and exact Git-object API routes. Specialist B
independently confirmed the API-route correction. Local execution was unavailable,
so actual event/API admission and those new tests remain CI verification items;
no cancellation authority or token write permission was introduced.

## Actual retirement of this mission's old Bespoke caches

Campaign 5's separate [maintenance job](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46282067556/job/141406261028)
completed successfully at exact implementation `908215dea7a91f42fcee6fdedc298b58b16c5e4f`.
Specialist C independently checked the original
[retirement receipt](evidence/campaign-005/cache-retirement/retirement.json)
and its [origin and digest record](evidence/campaign-005/cache-retirement/EVIDENCE-ORIGIN.json).
Artifact `15318786204` has archive SHA-256
`9cd38f9e3c9d2e68abe7880e9b4fe386b1e2886919a1d4b123343ca83bc6c062`;
the unmodified `retirement.json` has SHA-256
`615c69ee0d30ee4781d850d2eecf273c009dcf63df8328286064bdb258d8f98e`.

The initial inventory selected exactly two matching Bespoke/Linux cache IDs,
`11275172007` and `11275292441`, both on `refs/pull/832/merge`. Each deletion
returned HTTP 204. The final inventory contained no matching Bespoke cache and
preserved all five Element entries unchanged. The selected/deleted ID sets and
before/after inventory difference agree exactly. This proves the narrow actual
retirement at the receipt's timestamp; it does not resolve the font permission
gap or permit new Bespoke binary-cache publication.

The one-time cleanup job was subsequently removed from the reusable workflow.
GitHub's [official permission reference](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
allows called workflows to retain or reduce caller token permissions. Retaining
the completed job's write request would impose an unnecessary caller constraint;
the documentation does not establish an exception for a conditionally skipped
job. This removal preserves the actual historical retirement evidence and keeps
the current qualification interface read-only. Campaign 7 subsequently validated
the actual reusable call with read-only token permissions in all four lanes;
the module outcomes remain separately failed or blocked as recorded above.

To obtain that witness without running two duplicate matrices, a minimal
pull-request wrapper now calls `./.github/workflows/vst-independent-hosts.yml`
with the exact PR head input and read-only permissions. The main workflow retains
`workflow_call` and manual dispatch but no direct PR trigger. GitHub explicitly
documents that this relative reference resolves to the caller workflow's same
commit. Local YAML and trigger/permission inspection establish the intended
structure; campaign 7 supplies the subsequent server-side invocation witness.
The prior-head guard described above addresses the observed accumulated PR-diff
trigger separately.

## Remaining limits and successor requirements

- **No four-lane M0 completion from build receipts.** Each platform/host needs an
  eligible native distribution and actual loaded-instance evidence. Linux still
  needs an admitted distribution. Element/Windows has two narrower active-state
  round trips and deliberate refusals but still fails stopped restoration.
  Bespoke/Windows campaign 6 identifies insufficient actual OpenGL capability.
  Campaign 7 then exposes a concrete Mesa build-tool selection defect; its
  reviewed correction and eventual software-graphics runtime still need actual
  validation.
- **No full M1 closure from the initial two fixtures.** They exercise one
  instrument or one effect, a fixed stereo path, initial parameter state,
  deterministic stimuli and explicit active versus stopped restoration.
  Instrument-to-effect chains,
  simultaneous instances, serial/parallel buses, latency/tails, bypass and
  configuration-specific expectations remain separate work. Delivering
  overlapping note-on/off stimuli does not establish per-note ownership or
  per-window release assertions; whole-render metrics do not establish an
  effect's complete transfer response. A native keyboard
  addition must prove its actual note-receiver routing before any modular MIDI
  claim.
- **No broad malformed-state safety claim.** Bespoke's tested malformed project
  uses a bounded native prefix and invalid JSON. Arbitrary serialized string
  lengths encounter upstream allocation limits that this adapter does not fix.
  A crash or timeout is a failed resilience case, not an expected refusal PASS.
- **No plugin custom editor claim from a host inspector.** Frozen initial
  plugins lack their own custom view. Native generic inspectors can prove actual
  host UI-to-parameter interaction; speech text entry, custom editor semantics,
  stock-application operation and physical owner audition still require their
  own witnesses.
- **No security sandbox or cryptographic build attestation.** Process lifetime,
  path and provenance checks address the explicit qualification failure modes.
  A plugin executes native code with the runner's user permissions. Reviewed
  manifests and trusted CI/source remain the admission boundary.
- **No automatic catalogue admission.** The frozen Windows package remains an
  infrastructure-only witness under HOLD. LOGOS and ARTICULUM wait for their
  corrected delivery lineage. Mandatory promotion gates require qualified
  actual campaigns, owner review and the existing mergedown authority.
- **Corresponding source must remain usable.** The cache includes original
  upstream/recursive sources and notices, the exact adapter/build scripts,
  dependency receipts and the official Boost archive. Reusing a local Bespoke
  source root with a changed adapter patch fails closed; choose a fresh root.
  Native host binaries are not published as audition downloads by this workflow.
- **CI projects are path-bound evidence.** Native saved projects refer to the
  original verified extraction path. Local entry points regenerate the graph
  using the owner's actual path; a copied CI project may need path rebinding.
  A portable, immediately usable stock-application audition pack requires its
  own successful portability and editor witness.
- **Bespoke hosted-cache publication is BLOCKED.** This mission has not yet
  identified a redistribution grant for the copied `frabk.ttf` and
  `frabk_m.ttf` runtime fonts. The workflow disables Bespoke cache restore/save
  while preserving source builds and actual runtime campaigns. Local build
  directories still contain their executables, and earlier internal caches
  remain historical facts. This is an unresolved evidence gap rather than an
  assertion about upstream's rights; Element's exact cache remains enabled.
  The exact-ref/exact-key maintenance job actually retired this mission's two
  matching legacy caches in campaign 5, as independently checked above. Earlier
  publication remains historical evidence; verified cleanup does not establish
  permission to publish these resources again.

The candidate remains independently inspectable infrastructure under
[Draft PR #832](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/832).
No finding or test result in this review authorizes merging, catalogue promotion,
release, or a claim of human listening acceptance.
