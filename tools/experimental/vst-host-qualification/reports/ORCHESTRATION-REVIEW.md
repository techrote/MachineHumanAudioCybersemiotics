# Independent host orchestration and adapter cross-review

Review date: 29 November 2026. Disposition: **Draft/HOLD**.

Specialist C reviewed both host extensions and the common qualification path;
the Element specialist and principal agent independently reviewed common
orchestration. This records software cross-review among the mission workers,
not independent human acceptance. The reviewed published baseline was
`99f6f3a47ff976f34ec5f17659ecc44c96b68d40`; corrections described below are part
of the commit containing this report. The principal campaign report retains
authority over live per-platform outcomes.
The integrated runtime-correction candidate is
`788efad88aa16aa5a325c426a811249ebc7f8263` (campaign 4); subsequent edits to this
review do not retroactively change evidence produced by earlier campaigns.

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
| Windows timeout exit was zero | Actual Windows campaign 2 exposed a job-close timeout receipt with `returncode == 0`. | Timeout now calls `TerminateJobObject` with exit code 124 before closing the job. The test continues to require both `timed_out` and an actual nonzero exit; it was not weakened to accept success. Windows re-execution is required to establish the correction on that platform. |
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

## Verification recorded by this workstream

The standard-library test suite passed **32 tests on Linux** after the fresh-root,
phase-WAV, malformed-container, cached-source, exact inner-binary path and scoped
cache-retirement corrections. The tests use
explicitly synthetic files, temporary Git repositories and ordinary child
processes. They are evidence about the checker and process controls, not MHAC
application hosting. Run the same suite locally with:

```sh
python -m unittest discover -s tools/experimental/vst-host-qualification/tests -v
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

## Remaining limits and successor requirements

- **No four-lane M0 completion from build receipts.** Each platform/host needs an
  eligible native distribution and actual loaded-instance evidence. Linux still
  needs an admitted distribution. Windows corrections need their actual runner
  results; local Linux tests cannot stand in for them.
- **No full M1 closure from the initial two fixtures.** They exercise one
  instrument or one effect, a fixed stereo path, stopped parameter state,
  deterministic stimuli and fresh restoration. Instrument-to-effect chains,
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
  A separate exact-ref/exact-key maintenance job implements retirement of this
  mission's old Bespoke caches with before/after evidence. Its code or synthetic
  tests do not establish that any live cache has actually been removed; that
  requires the successful real maintenance receipt.

The candidate remains independently inspectable infrastructure under
[Draft PR #832](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/832).
No finding or test result in this review authorizes merging, catalogue promotion,
release, or a claim of human listening acceptance.
