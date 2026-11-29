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
These original manifests retain the stopped-save scenario. Separate
[`Golden Receipt active-state`](fixtures/instruments/golden-receipt-windows-48k-256-active-state.json)
and [`Freeze Socket active-state`](fixtures/effects/freeze-socket-windows-48k-256-active-state.json)
manifests explicitly declare the additional one-block setup below; they do not
replace the originals or erase their observed restoration failures.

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
| `state_setup`, `state_setup_rationale` | Optional exact `one_silent_processing_block` or separately named `one_silent_processing_block_with_native_initial_midi`, with a source-appropriate rationale. Omission means stopped save before any callback. Every mode keeps its own mandatory ordering, parameter and audio evidence. |
| `state_setup_midi_by_host` | Required only by the native-initial-MIDI mode: exact ordered `element` and `bespoke` setup sequences. The original zero-MIDI mode rejects this field. These are expected observations, never instructions to inject, remove or replace the host's MIDI. |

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

By default, the save process constructs a real native graph, configures the
actual plugin, saves the host's native project before processing, and renders
deterministic stimuli. It terminates completely. A newly started restore process reads that
native project, reconstructs the graph and plugin state, verifies parameter
values without reapplying them, and renders the same stimuli.
Save, restore and every negative control receive distinct empty settings and
plugin-cache roots. The native project and verified module are the only
intentional shared inputs; a plugin's previous user preferences cannot supply
the restoration witness. Each process receipt records its isolation root.

Required report fields include `schema_version`, `case_id`, `invocation_id`,
`host`, `phase`, `status`, actual `loaded_module_path`, actual plugin identity
and parameter inventory/values, `native_session_path`, stable actual `topology`,
`audio`, and per-check `{status, detail}` records. Successful identity includes
the instantiated processor and controller CID. The native path must match the
verified extraction exactly: either its bundle directory or the exact
manifest-declared inner module binary. Some JUCE Windows descriptions identify
the loaded binary instead of its bundle. The raw observed path and derived
`loaded_path_kind` are retained; sibling files, prefixes and alternate binaries
are rejected.

`plugin.parameters` records the before-render saved/restored state.
`parameter_observation_phase: before_render` and `post_render_plugin.parameters`
make active-automation observations explicit. The runner verifies the last
requested value for each automated parameter. MIDI event sample offsets remain
part of the deterministic stimulus; v1 parameter changes are at block boundaries.

`audio` must include actual frames, channels, sample rate, finite status,
RMS, peak and a real PCM/IEEE WAV path inside that process phase's output. A
restore report cannot reuse the save phase's specimen. The runner reads
the complete bounded WAV, rejects nonfinite/truncated samples, recomputes its
metrics, checks case-specific bounds, and compares every sample across the
fresh-process round trip. Native topology and parameter state are compared
separately, with the declared tolerance for serialized normalized parameters.
The native project bytes must remain unchanged during restoration. Callback
counts prevent a bypassed effect's nonzero input from masquerading as evidence
that the plugin actually processed audio. Seeded noise uses xorshift32 with
shifts 13/17/5, seed zero remapped to one, and identical sample conversion in
both adapters.

### Explicit active-save state setup

The optional `one_silent_processing_block` scenario runs one declared native
graph callback before save. Fresh restoration must already recover the requested
parameters **before any callback or reassignment**, then runs the identical
declared setup before its primary render. This is a distinct active-save
qualification; it cannot establish stopped-edit state fidelity. The original
stopped cases remain in the campaign and retain their own host-specific outcomes.

The actual frozen Golden Receipt and Freeze Socket implementations publish
controller parameter changes to their component state snapshot during processing.
Their native saved state contains parameters rather than transient DSP phase.
The separate case rationale is restricted to those exact sources and their
48 kHz, 256-frame layout; it is not a universal warmup policy. The source-based
diagnosis and saved-component observations are retained in the
[independent state review](reports/bespoke/element-stopped-state-independent-review.json).
The primary fresh-process sample comparison remains decisive.

Every successful original zero-MIDI active-state phase requires a `state_setup` object with:

| Evidence | Mandatory value or observation |
|---|---|
| `mode` | `one_silent_processing_block`. |
| `timing` | Save: `before_native_save`; restore: `after_native_restore_and_parameter_verification`. |
| `native_process_calls_before`, `native_process_calls_after` | Absolute observations `0` and `1` for the actual instance; the observer is not reset before this assertion. |
| `parameters_before` | Full actual ordered ID/name/value inventory observed before the setup callback. Initial requested values must already agree within the declared tolerance, including in the fresh restore process. |
| `input_peak`, `midi_event_count`, `stimulus_parameter_event_count` | All zero: silent input, no MIDI delivered to the plugin and no fixture parameter events during setup. Queued initial host parameter edits may be delivered by the native callback. |
| `audio` | A separate finite WAV of exactly `block_size` frames, expected output channels and sample rate, and actual callback/frame deltas `1` / `block_size`. Reported RMS/peak must agree with independently read samples. |
| `order` | Exact sequence below, appended at the corresponding actual operations. Extra stages such as reapplying restored parameters fail. |

Save order is `initial_parameters_verified`, `silent_native_callback`,
`native_session_saved`, `primary_render`. Restore order is
`native_session_loaded`, `restored_parameters_verified`, `silent_native_callback`,
`primary_render`. The setup specimen must be inside its fresh process's output
directory and distinct from the main WAV. A save specimen cannot supply restore
evidence. Primary audio and native callback counts exclude the separately
observed setup: the initial fixtures still require 375 calls and 96,000 frames
for their main render. The result labels `state_qualification_mode` as
`active-save-after-one-silent-block` or `stopped-save`.

### Separately declared native initialization MIDI

The original zero-MIDI setup remains unchanged. Bespoke campaign 9 actually
delivered 17 MIDI messages in the first native callback and refused the original
setup before native save. That result remains FAIL. Its count-only observation
does not establish the bytes or their semantic effect. The exact pinned
[VSTPlugin source](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.cpp)
supports a separate expectation: initialization of 17 modulation slots can
produce channel-pressure value 63, on channel 1, at offset 0.

The additive POLYPHONEME fixtures use
`one_silent_processing_block_with_native_initial_midi` and explicitly declare:

- `state_setup_midi_by_host.element`: an empty array.
- `state_setup_midi_by_host.bespoke`: exactly 17 ordered
  `{"sample_offset": 0, "bytes": [208, 63]}` observations.

The declaration does not inject these messages. The adapter observes actual
input immediately before the real plugin callback, with a bounded fixed capture,
and publishes it only for completed processing. No native MIDI is suppressed,
replaced or cleared. No hidden warmup or parameter reassignment is permitted.
A different sequence, incomplete capture or overflow fails this separate case.

The setup report must retain `native_input_midi_messages`,
`native_input_midi_total_count` and `native_input_midi_overflow: false`.
`midi_event_count` must equal the complete observed sequence length. Bespoke's
absolute MIDI counters must show zero before the first callback and the same
observed length afterward. Element must observe zero input events before
reporting an empty sequence. The common contract bounds setup sequences to 64
messages, checks channel-voice message lengths and integer bytes/offsets, and
compares every ordered message against the host's explicit declaration.

All other setup conditions remain mandatory: exactly one callback of 256
frames for these fixtures, silent audio input, zero fixture parameter events,
full restored parameter observation before any callback, native save after the
declared setup, a distinct setup WAV, and the unchanged 375-call/96,000-frame
primary rendering. The result uses the distinct label
`active-save-after-declared-native-initial-midi`. Original stopped and
zero-MIDI fixtures retain their original identities and outcomes.

The new Bespoke observer also records primary actual plugin-input MIDI in
`audio.native_input_midi_messages`, with absolute primary `frame`, block-local
`sample_offset` and raw `bytes`. The common verifier checks the complete bounded
sequence (at most 256 messages of at most 16 bytes), typed count, overflow,
monotonic in-range timing, and cumulative counters. The observed primary frame
must equal its block start plus the actual sample offset. Absolute pre-primary
callback/frame/MIDI observations must match the declared setup, so an extra
callback cannot be hidden between setup and primary rendering. The observer
window can restart; native plugin counters and state do not reset.

Fixture dispatch and actual plugin input remain separate observations. Native
host initialization or modulation may contribute messages in addition to the
declared notes. An older receipt lacking the primary observer does not establish
a complete input sequence. Element's absent primary byte observation is kept
explicitly absent; the gate does not manufacture it from the fixture.

Processes receive a minimal environment with isolated settings/temp paths and
no GitHub tokens. Host-specific settings hooks are still required where native
OS APIs ignore environment variables. POSIX process groups are killed after
completion. Windows uses a kill-on-close Job Object: it creates the child
suspended, assigns it to the job, then resumes the documented initial thread.
An expired timeout explicitly terminates the job with a nonzero exit code.
Timeouts and surviving descendants cannot silently contaminate the next phase.
This is process-lifetime containment, not a sandbox against a hostile plugin.
The actual exit must also match the adapter protocol: successful phases exit 0,
Element's structured refusal exits 1, and Bespoke's structured refusal or
completed startup BLOCKED result exits 2. An access violation, signal or other
unexpected exit is FAIL even when the application left an initial BLOCKED JSON
receipt. The same check applies to deliberate negative controls.

After every Bespoke startup, phase or negative process, the runner separately
collects the native handler's exact `crash_YYYY-MM-DD_HH-MM.txt` names from that
process's `BESPOKE_DATA_DIR`. Only regular UTF-8 text is retained: at most eight
files, 1 MiB per file and 4 MiB total, with a 1,024-entry scan limit and a
two-second collection deadline. Links, reparse points, directories, binary NUL
data and unrelated filenames are refused. The receipt identifies truncated
prefixes and their digest scope; complete files retain their original byte
digest. These text diagnostics are copied outside the excluded isolated profile.
The collector never copies bundled examples, resources or dumps and cannot
change the process or qualification status.

### Linux graphical session prerequisite

Graphical host execution uses a fresh Xvfb server and an actual Openbox window
manager. Campaign 9's bare Xvfb Element run terminated with X11 `BadAtom`, an
`X_ChangeProperty` request and atom zero after core specimens were written.
The source-supported correction supplies a real window manager; it neither
synthesizes atoms nor suppresses native errors. This is a separate environment
facility and gives no custom-editor attachment or authored-interaction credit.

`linux_graphical_session.py` wraps the existing startup or campaign command.
Before and after that command it verifies the launched Openbox executable,
live PID, root/child `_NET_SUPPORTING_WM_CHECK`, `_OPENBOX_PID`, manager name
and existing nonzero `WM_PROTOCOLS`, `WM_DELETE_WINDOW` and `WM_TAKE_FOCUS`
atoms. It refuses to replace an existing manager and keeps bounded probe,
command, readiness and cleanup receipts. Before launching children it enables
and verifies Linux child-subreaper behavior. After manager/process-group
cleanup, a ten-second cleanup observes only this wrapper's direct or adopted
children and proves current parentage with nonblocking waitpid before
signalling or reaping them. A detached native session cannot outlive an expired
outer campaign silently; remaining descendants make the environment fail. The WM and probes receive a sanitized
environment with private HOME/XDG/TMP roots and no artifact credentials; the
wrapped acquisition command retains its existing environment. Normal runtime
plugin isolation still removes those credentials before plugin execution.

The Linux workflow installs `openbox` and `x11-utils` before recording its
actual package/version inventory. The separate nine-test boundary suite checks
malformed/stale readiness, token exclusion, manager launch failure, kernel
containment refusal and owned-descendant cleanup. Linux runs a real detached
orphan regression; Windows checks explicit non-Linux refusal. These tests do
not constitute an actual X11 witness. Native campaigns must establish that the manager
was ready and that the original application operation completed. Startup is
bounded at 180 seconds around the existing 90-second process probe; the Linux
campaign wrapper is bounded at 3,600 seconds, with the existing per-process
120-second limits inside it. The job itself remains bounded at 120 minutes.
Private WM profiles are excluded from uploaded evidence alongside other
isolated profiles; exact readiness and process logs remain available.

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
image/version and installed Linux package identity. Python is pinned separately
to the versions actually observed on the two hosted platforms: 3.12.16 on Linux
and 3.12.10 on Windows. The complete Linux package/version text accompanies its
digest; the receipt labels the digest encoding so the inventory can be checked
independently. Windows Element uses the
official [Boost 1.87.0 source ZIP metadata](https://archives.boost.io/release/1.87.0/source/boost_1_87_0.zip.json)
with a literal archive SHA-256 in the lock. The bounded extractor retains only
source headers and the license for compilation, hashes the complete selected
tree, and keeps the original complete source archive. It does not assume the
runner has Boost installed or consume a binary installer. Bespoke has no Boost
provisioning dependency.

The reviewed Windows Bespoke profile additionally requires the exact
[`windows-opengl-lock.json`](adapters/bespoke/windows-opengl-lock.json) dependency
lock, whose SHA-256 is bound by `HOST-LOCK.json`. It specifies the official Mesa
26.2.8 source archive, WinFlexBison generator archive, five exact Python wheels,
Python 3.12.10 and all Meson options. The opt-in provider builds only software
WGL/softpipe with MSVC and Ninja, disables automatic dependency selection and
downloads, and records actual configured options, compilers, tool hashes,
source/tool inventories, source notices and PE imports. Its two DLLs are copied
beside the isolated Bespoke executable; it does not install a system driver or
change system DLLs. The original archives and complete extracted source remain
in the recorded local build work root. Bespoke binary publication remains held.

The common verifier requires the exact adjacent `opengl32.dll` and
`libgallium_wgl.dll` inventory, AMD64 architecture and hashes before and after
each process. Actual native `GetModuleHandleW` / `GetModuleFileNameW` observations
must identify those same files, and the actual OpenGL context must identify
the locked Mesa version and softpipe renderer. A version string alone cannot
establish the dependency identity. The isolated runtime forces
`GALLIUM_DRIVER=softpipe` and forbids Mesa GL/GLES/GLSL/extension/version-stamp
override environment variables. Compiler provenance explicitly includes the
small MSVC flag/search-path set `CL`, `_CL_`, `LINK`, `_LINK_`, `INCLUDE`, `LIB`
and `LIBPATH`; the Mesa subbuild separately clears inherited flag overrides
and records its effective search inputs. Source review and synthetic dependency
tests do not establish a successful Windows OpenGL build or application launch;
those require the campaign's actual build, loaded-DLL and graphics receipts.

No approximate restore-key fallback is used. Cached receipts and executable
hashes are reverified before use. Bespoke's external runtime resource tree is
also inventoried and rehashed before cache reuse and application execution;
executable identity alone does not establish resource identity.
The actual cached source and recursive dependency checkouts are reverified too:
HEAD, tree, staged and unstaged tracked changes, all untracked files including
ignored files, the exact declared Bespoke patch and its two byte-matched adapter
copies. An undeclared source can enter a CMake glob without changing HEAD and is
therefore refused. Builds stay outside source trees. A local Bespoke root with
an older applied qualification patch fails closed; use a fresh `--root` after
changing that patch instead of silently discarding or rewriting the old source.
Cache restoration and saving are separate workflow steps. A successfully
verified host build and matching source are saved before plugin qualification,
so an unavailable Linux distribution or a genuine plugin failure cannot prevent
reuse of an otherwise qualified expensive host build.
This hosted cache policy currently applies to Element only. Bespoke's copied
runtime includes `resource/frabk.ttf` and `resource/frabk_m.ttf`; a redistribution
grant for those font resources has not yet been identified by this mission.
That evidence gap does not assert that upstream lacks rights. Bespoke Actions
cache restoration and publication are disabled pending resolution, and its M2
hosted-cache qualification is BLOCKED. Source builds, local build-tree reuse and
all runtime campaigns continue. Receipts distinguish local binary presence from
hosted cache publication permission. Earlier internal cache publication remains
historical evidence; this policy does not retroactively claim it did not occur.
A separate one-time maintenance job retired only keys matching
`mhac-host-v1-(linux-x86_64|windows-x64)-bespoke-[0-9a-f]{64}` on
`refs/pull/832/merge` or `refs/heads/mhac-vst-independent-hosts-001`. It executed
trusted exact mission code, with its own `actions: write` job token and no
host/plugin execution, using the documented
[cache list/delete API](https://docs.github.com/en/rest/actions/cache) and
[job-local cleanup permission](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manage-caches).
The [actual campaign 5 receipt](reports/evidence/campaign-005/cache-retirement/retirement.json)
retains initial inventory, selected IDs, every deletion outcome and final
inventory proving absence of the two matching caches. Other hosts, key shapes
and refs were outside its scope. After successful retirement, the cleanup job
was removed from the reusable workflow. Its bounded helper, tests, original
receipts and exact historical workflow remain reviewable; no routine
qualification caller needs Actions write permission for completed maintenance.

The four CI lanes build their hosts independently. The first campaign's two
Windows fixtures consume the audited frozen #819 archive. That initial campaign retained Linux module hosting as BLOCKED because no exact
Linux distribution had been admitted. The later additive POLYPHONEME scenarios
consume authenticated #837 candidate distributions on both platforms solely as
infrastructure witnesses under the existing Draft/HOLD disposition. LOGOS and ARTICULUM remain deferred while their corrected
distribution mission closes. No MHAC plugin is rebuilt inside this workflow.
After a successful host build, a separate bounded startup probe launches the
actual application (under Xvfb on Linux) with a deliberately missing module.
Its exact structured refusal proves only the source-defined point reached:
Element's module-path preflight before native Context/engine creation, or
Bespoke's scan boundary after graphical/resource startup. It consumes
no plugin artifact, grants no negative-control credit without a positive case,
and cannot turn missing-distribution BLOCKED into a hosting PASS. An adverse
startup result is retained separately and also preserves a failing CI outcome;
the artifact campaign still runs so both facts remain inspectable.

The small [pull-request caller](../../../.github/workflows/vst-independent-hosts-request.yml)
handles explicit campaign-request or workflow changes and calls the four-lane
[reusable workflow](../../../.github/workflows/vst-independent-hosts.yml).
The latter has only `workflow_call` and `workflow_dispatch` triggers, avoiding a
duplicate direct pull-request campaign. The caller uses GitHub's supported
[same-commit relative workflow reference](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows),
passes the literal PR head as `infrastructure_sha`, and grants contents/actions
read permissions only. The reusable workflow also supports an exact `case_id`
filter for targeted execution.
Reusable callers must supply a literal `infrastructure_sha`; checkout is fixed
to the principal infrastructure repository and verifies that exact commit/tree.
This is separate from the plugin producer SHA/tree in each manifest. Callers
should pin their reusable `uses: ...@COMMIT` to the same reviewed infrastructure
revision. A workflow file on a Draft branch is not proof that the default branch
currently exposes manual dispatch or reusable invocation; those routes require
their own actual execution witness before adoption.
Qualification jobs use free hosted Windows/Linux runners with read-only
contents/actions permissions, bounded job/process duration and failure-preserving
evidence uploads. All active jobs request only read permissions. GitHub's
[reusable workflow permission rule](https://docs.github.com/en/actions/reference/workflows-and-actions/reusing-workflow-configurations)
permits a called workflow to retain or reduce caller token permissions; the
completed write-scoped cleanup job is no longer part of this interface. The actual campaign 7 and later read-only reusable executions provide this
invocation witness; their exact implementation and called-workflow identities
remain part of the corresponding campaign evidence. The caller and checked-out implementation identities
remain separately visible in the existing `github_workflow_ref`,
`github_workflow_sha` and infrastructure commit/tree receipt fields. Isolated application profiles are
excluded from evidence uploads because they may contain stock examples or driver
caches; requested native projects, audio and process reports remain outside those
profiles and are retained.
Element host binaries may be cached for builds; Bespoke hosted binary cache
publication is held as described above. Neither is published as an audition
download. The local build tree and any permitted hosted cache retain the original host and recursive dependency sources and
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
