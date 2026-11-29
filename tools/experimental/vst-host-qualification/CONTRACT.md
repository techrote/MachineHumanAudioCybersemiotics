# Independent application host qualification contract v1

Refs [#831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831).
This is an opt-in experimental infrastructure contract. It does not change the
research programme, frozen plugin sources, class IDs, parameter semantics,
catalogue promotion authority, or human acceptance gates. The owner's mission
and issue explicitly authorize implementation outside accepted main's original
research-only scope and require Draft/HOLD rather than the runbook's ordinary
merge disposition.

## Evidence and status

`PASS`, `FAIL`, `BLOCKED`, and `SKIP` apply to individual checks and declared
cases. They are not interchangeable. A case passes only after both actual-host
processes pass every `required_checks` item, measured audio and native state
agree within the case's tolerances, the extracted bundle remains unchanged,
and deliberate application-level negative controls refuse at their intended
stage. A successful scan, an executable build, or a missing report cannot pass.

The initial cases explicitly require discovery, identity, processing, parameter
state, native state, and topology. They optionally attempt editor interaction.
`exercise_editor: true` requests the attempt; including `editor` in
`required_checks` additionally makes an unavailable editor block the case.
Every optional status remains in the result. A functional case PASS is scoped
to that fixture; `milestone_m1_status` remains BLOCKED until the wider graph,
editor, configuration, speech and resilience coverage is qualified.

The result keeps these independent evidence classes:

| Class | Meaning |
|---|---|
| `instrumented-application` | The pinned application engine/modules and native serialization exercised through a separately identified qualification extension. |
| Stock application | The unmodified standalone application opened and exercised independently. Building or running the extension does not supply this witness. |
| Custom plugin editor | The actual plugin's supplied editor. A native host parameter inspector must identify itself as such. |
| Physical owner audition | Actual owner listening and creative evaluation. No machine report supplies it. |

Element and Bespoke are distinct application integrations, both using JUCE VST3
hosting. They are not independent low-level VST3 implementations.

## Canonical input and artifact identity

The actual first manifests are
[`golden-receipt-windows-48k-256.json`](fixtures/instruments/golden-receipt-windows-48k-256.json)
and [`freeze-socket-windows-48k-256.json`](fixtures/effects/freeze-socket-windows-48k-256.json).
They are complete reviewed records, not templates containing placeholder hashes.

| Field | Rule |
|---|---|
| `schema_version`, `case_id` | Version 1 and a stable filename-safe case identifier. |
| `source` | Principal repository, literal 40-hex commit and tree. No floating branch. |
| `artifact` | Exact Actions artifact ID, producer run ID, name, complete outer ZIP SHA-256 and, for a nested delivery, exact inner path and SHA-256. |
| `disposition` | `qualified-distribution` or `infrastructure-witness-only`; the latter requires a retained hold reason. Neither authorizes promotion. |
| `platform` | `windows-x64` or `linux-x86_64`; matching native execution is mandatory. |
| `bundle_path`, `module_binary`, `payload` | Exact extracted bundle, module binary relative to it, and complete relative filename-to-SHA-256 map. Extra or missing bundle files fail. |
| `plugin` | Exact processor/controller CIDs, actual factory name, instrument/effect category and ordered parameter IDs/names from the frozen source. |
| `sample_rate`, `block_size`, `frame_count`, `channels` | Explicit processing layout, with complete blocks and bounded frame counts. |
| `parameters` | Requested normalized initial values. Restore must recover them from native state, not reapply them from the request. |
| `stimuli` | Ordered sample-frame MIDI note-on/off, CC, or block-boundary parameter changes. MIDI channels are 1–16; velocities are normalized 0–1. |
| `input_signal` | Silence, sine, impulse or deterministic seeded noise; bounded amplitude and explicit signal settings. |
| `expected` | Per-case RMS/peak bounds, sample comparison tolerance and normalized-parameter tolerance. There is no universal experimental-plugin energy criterion. |
| `required_checks` | Explicit required checks; discovery, identity and actual processing cannot be removed to turn a scanner into a host qualification. |
| `negative_controls` | Nonempty explicit case policy naming each mutation, its expected FAIL stage and rationale. A no-signal control is optional and requires this case's positive RMS floor; self-generating effects must choose appropriate controls. |
| `processing_witness` | `native-instance-callback-count`; the real application's callback observer must witness the exact block and frame count for the loaded plugin. |

Acquisition verifies the live Actions metadata: the successful completed producer
run and artifact must name the literal source commit, and GitHub's commit tree
must agree. GitHub's artifact digest, when supplied, must agree with the reviewed
digest. It then rehashes the original downloaded archive, any declared inner
archive, every bundle file and the actual binary. It structurally checks
PE32+ AMD64 or ELF64 x86-64 before execution.

Saved API metadata can be replayed with `--metadata` for local offline work;
the result labels this `saved-api-receipt`, not a fresh GitHub verification.
The reviewed manifest remains the trust anchor. Neither an embedded receipt
nor a freely rewritten JSON report is a cryptographic attestation by itself.

ZIP extraction rejects absolute/traversal paths, backslashes and drive prefixes,
control characters, Windows device names, case-fold collisions, duplicate paths,
file/directory prefix collisions, links, special files and encrypted members.
It validates the entire directory before writing into a new isolated root and
bounds file count, single-file size, total expansion and compression ratio.

Steinberg's actual `moduleinfo.json` writer in the consumed distribution emits
trailing commas. A dedicated quote/escape-aware scanner tolerates that one
extension for moduleinfo only. Manifests and adapter reports remain strict JSON;
duplicate keys, NaN/Infinity, exponent overflow and malformed data fail. Factory
moduleinfo is packaging evidence. Runtime class identity must still come from
the component actually instantiated by the application, never from byte-pattern
guessing or an echoed expected CID.

## Application adapter protocol

Both opt-in adapters accept the same arguments:

```text
--mhac-case ABSOLUTE_CASE_JSON --mhac-output ABSOLUTE_RESULT_JSON --mhac-phase save|restore
```

The runner adds `module_path`, `native_session_path`, and a fresh random
`invocation_id` to the reviewed input. These paths belong to the isolated case
directory. The output must echo the case and invocation identities and identify
the actual host and phase. A stale report with a different nonce is rejected.

The save process constructs a real native graph, configures the actual plugin,
saves the host's native project before processing, and renders deterministic
stimuli. It terminates completely. A newly started restore process reads that
native project, reconstructs the graph and plugin state, verifies parameter
values without reapplying them, and renders the same stimuli.

Required report fields include `schema_version`, `case_id`, `invocation_id`,
`host`, `phase`, `status`, actual `loaded_module_path`, actual plugin identity
and parameter inventory/values, `native_session_path`, stable actual `topology`,
`audio`, and per-check `{status, detail}` records. Successful identity includes
the instantiated processor and controller CID. The native path must match the
verified extraction exactly.

`plugin.parameters` records the before-render saved/restored state.
`parameter_observation_phase: before_render` and `post_render_plugin.parameters`
make active-automation observations explicit. The runner verifies the last
requested value for each automated parameter. MIDI event sample offsets remain
part of the deterministic stimulus; v1 parameter changes are at block boundaries.

`audio` must include actual frames, channels, sample rate, finite status,
RMS, peak and a real PCM/IEEE WAV path inside the case output. The runner reads
the complete bounded WAV, rejects nonfinite/truncated samples, recomputes its
metrics, checks case-specific bounds, and compares every sample across the
fresh-process round trip. Native topology and parameter state are compared
separately, with the declared tolerance for serialized normalized parameters.
The native project bytes must remain unchanged during restoration. Callback
counts prevent a bypassed effect's nonzero input from masquerading as evidence
that the plugin actually processed audio. Seeded noise uses xorshift32 with
shifts 13/17/5, seed zero remapped to one, and identical sample conversion in
both adapters.

Processes receive a minimal environment with isolated settings/temp paths and
no GitHub tokens. Host-specific settings hooks are still required where native
OS APIs ignore environment variables. POSIX process groups are killed after
completion. Windows uses a kill-on-close Job Object: it creates the child
suspended, assigns it to the job, then resumes the documented initial thread.
Timeouts and surviving descendants cannot silently contaminate the next phase.
This is process-lifetime containment, not a sandbox against a hostile plugin.

## Negative controls and review gates

After the same binary and case pass the positive save/restore baseline, the
runner executes the manifest's declared controls. The first cases declare
missing module, wrong processor CID, malformed native state, and no-signal
variants. Each control requires a nonzero exit, matching fresh
report identity, structured FAIL/error and refusal at its intended stage.
The refusal must also carry the specific expected error, so an unrelated
same-stage failure cannot receive credit.
Crashes, hangs, absent reports or an earlier unrelated failure remain failures
of the control; they are not credited as correct rejection.

Bespoke's first malformed-state fixture uses a bounded native header and invalid
layout JSON. Upstream native stream readers do not establish a general safe
bound for arbitrary attacker-controlled string lengths. Arbitrary-length
malformed-state resilience remains unqualified and must not be inferred from
this syntax-refusal witness.

The synthetic tests in `tests/` exercise the orchestration checker and process
containment with artificial files/processes. They are explicitly not substitute
MHAC plugins and cannot qualify either application. Actual application negative
results belong in each real case's `negative_controls` and logs.

`result.json` and JUnit preserve failures even when both process phases passed
and a later state/audio comparison failed. Missing platform distributions are
BLOCKED in the campaign and produce a nonzero CI outcome. No Windows module,
source-only build or synthetic module may substitute for a missing Linux payload.

## Builds, cache, CI and retained limits

[`HOST-LOCK.json`](HOST-LOCK.json) pins original upstream source commits/trees,
every recursive dependency, and Element's separately fetched JUCE/sol2 sources.
The build cache key also includes adapter and build-orchestrator bytes, build
policy, actual compiler identity/environment, CMake, Ninja, Python, OS runner
image/version and installed Linux package identity. Windows Element uses the
official [Boost 1.87.0 source ZIP metadata](https://archives.boost.io/release/1.87.0/source/boost_1_87_0.zip.json)
with a literal archive SHA-256 in the lock. The bounded extractor retains only
source headers and the license for compilation, hashes the complete selected
tree, and keeps the original complete source archive. It does not assume the
runner has Boost installed or consume a binary installer. Bespoke has no Boost
provisioning dependency.
No approximate restore-key fallback is used. Cached receipts and executable
hashes are reverified before use. Bespoke's external runtime resource tree is
also inventoried and rehashed before cache reuse and application execution;
executable identity alone does not establish resource identity.
Cache restoration and saving are separate workflow steps. A successfully
verified host build and matching source are saved before plugin qualification,
so an unavailable Linux distribution or a genuine plugin failure cannot prevent
reuse of an otherwise qualified expensive host build.

The four CI lanes build their hosts independently. The first campaign's two
Windows fixtures consume the audited frozen #819 archive. Both Linux host builds
are attempted, but Linux plugin hosting remains BLOCKED until an eligible Linux
distribution exists. LOGOS and ARTICULUM remain deferred while their corrected
distribution mission closes. No MHAC plugin is rebuilt inside this workflow.

The workflow supports explicit pull-request campaign requests,
`workflow_dispatch` and `workflow_call`, plus an optional exact `case_id` filter.
Reusable callers must supply a literal `infrastructure_sha`; checkout is fixed
to the principal infrastructure repository and verifies that exact commit/tree.
This is separate from the plugin producer SHA/tree in each manifest. Callers
should pin their reusable `uses: ...@COMMIT` to the same reviewed infrastructure
revision. A workflow file on a Draft branch is not proof that the default branch
currently exposes manual dispatch or reusable invocation; those routes require
their own actual execution witness before adoption.
It uses free hosted Windows/Linux runners with read-only contents/actions
permissions, bounded job/process duration and failure-preserving evidence uploads.
Host binaries are cached for builds, not published as audition downloads.
The cache retains the original host and recursive dependency sources and
notices, plus `corresponding-source/` containing the exact external adapter,
orchestration/build scripts, host lock, contract and any official Boost source
archive. `SOURCE-INVENTORY.json` names these paths and source identities.
Any future redistribution of modified GPL hosts must include appropriate notices,
corresponding source, patches and the full applicable dependency obligations.

The initial implementation does not complete catalogue adoption, instrument-to-
effect chains, parallel routing, broad configuration/latency/tail coverage,
speech stopped-editor authoring, stock-application qualification or physical
owner audition. Those remain explicit successor work after these functional
vertical slices qualify. New gates must not become mandatory before independent
review and successful actual application campaigns establish their reliability.
