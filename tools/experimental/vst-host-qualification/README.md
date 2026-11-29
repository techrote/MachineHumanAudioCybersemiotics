# MHAC independent application hosts

**VST-INDEPENDENT-HOSTS-001 · Draft/HOLD · opt-in infrastructure candidate**

This programme adds actual Element and Bespoke application integration to MHAC's
existing native, sanitizer, Steinberg SDK, Pedalboard and distribution checks.
It consumes exact extracted distribution modules. It does not compile replacement
MHAC plugins or authorize catalogue promotion, mainline merge or listening acceptance.

Principal tracking: [issue #831](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/831)
and [Draft PR #832](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/832).
The existing [mergedown programme #607](https://github.com/techrote/MachineHumanAudioCybersemiotics/issues/607)
retains package admission and promotion authority.

## Read this evidence boundary first

The implementation is a qualification candidate, not an assertion that four host
lanes have passed. A build is distinct from a module load; a load is distinct from
processing; and an instrumented application is distinct from the stock application.
Each campaign preserves these distinctions in JSON and JUnit.

The first reviewed input is the actual frozen #819 Windows artifact, retained
as an **infrastructure witness only** while its programme HOLD remains in force.
It supplies Golden Receipt, an instrument, and Freeze Socket, an effect. LOGOS
and ARTICULUM await their corrected eligible distributions. Campaigns 1–8
recorded Linux module hosting as BLOCKED because those requests supplied no
Linux input. The additive campaign-009 request now includes the authenticated
#837 POLYPHONEME candidate on Windows and Linux, solely as an infrastructure
witness under its own Draft/HOLD. Its actual host results must be established
separately; package inspection alone earns no hosting credit.

| Evidence class | What it can establish |
|---|---|
| Acquisition receipt | Exact source/run/archive/bundle identity and safe extraction; no application execution. |
| Host build receipt | Exact source, dependencies, build recipe, toolchain and executable; no plugin qualification. |
| Instrumented application case | Declared actual graph, component, callback, parameter, native state and audio witnesses. |
| Stock application witness | Separate unmodified application opening and exercising the generated project. |
| Physical owner audition | Owner listening and creative judgement; never inferred from CI. |

A PASS applies to the declared case and its required checks. Optional graphical
checks retain their own status. The broad M0–M3 milestones remain open wherever
their coverage is incomplete. No new mandatory promotion gate is installed.

## Architecture and source map

The common runner verifies the distribution, constructs an isolated runtime case,
launches a bounded save process, waits for it to terminate, and launches a fresh
restore process. It independently reads the WAV specimens, compares native
topology and parameter observations, verifies that saved project bytes did not
change during restoration, and executes declared negative controls.

| Component | Responsibility |
|---|---|
| [CONTRACT.md](CONTRACT.md) | Versioned input, output, status, identity, processing and negative-control rules. |
| [HOST-LOCK.json](HOST-LOCK.json) | Literal upstream commit/tree, recursive dependency and build-policy pins. |
| [Element adapter](adapters/element/README.md) | Real `kv::element`, plugin manager, graph nodes/routing and native `.els` serialization. |
| [Bespoke adapter](adapters/bespoke/README.md) | Opt-in instrumented application, actual `VSTPlugin`, `ModularSynth` audio pipeline and native `.bsk` serialization. |
| [Acquisition](orchestration/acquire.py) | Live producer metadata, archive hashes, bounded safe extraction, complete payload and architecture checks. |
| [Host builder](orchestration/build_host.py) | Source checkout, complete cache identity, dependency/build receipts and corresponding-source preservation. |
| [Case runner](orchestration/run.py) | Separate processes, actual reports/specimens, fresh-state comparisons and application-level refusal controls. |
| [Linux graphical session](orchestration/linux_graphical_session.py) | Bounded real Openbox startup, live manager/protocol readiness and cleanup inside Xvfb; no editor or plugin qualification credit. |
| [Campaign runner](orchestration/campaign.py) | Explicit platform admission, optional single-case targeting and campaign JSON/JUnit. |
| [Campaign request](campaign-request.json) | Reviewed explicit request; change its sequence to request a new PR campaign. |
| [Workflow](../../../.github/workflows/vst-independent-hosts.yml) | Four independent hosted lanes with failure-preserving evidence. |
| [PR caller](../../../.github/workflows/vst-independent-hosts-request.yml) | Explicit reviewed PR campaigns call the reusable workflow with the exact infrastructure head and read-only permissions. |
| [Initial reconciliation](reports/RECONCILIATION-20261129.md) | Repository/programme ownership, admission decisions and independent byte audit. |
| [Principal review](reports/PRINCIPAL-REVIEW.md) | Independent checks, actual native processing, stopped-state failure, Windows startup crash and retained evidence. |

Both applications use JUCE VST3 hosting. They supply distinct application graphs,
settings, parameter surfaces and project systems, rather than two wholly
independent low-level VST3 implementations. Their adapter READMEs provide the
source-linked architectural investigation and exact automation boundaries.

## Pinned hosts and build prerequisites

| Host | Commit | JUCE | Qualification extension |
|---|---|---|---|
| Element | `b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac` | 8.0.13, `7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2` | Separate console target using the same native library as `test_element`; generated source copies isolate settings and observe actual callbacks. |
| Bespoke | `e5195c38fdb2a7de5372a5e6d86fc63a0e433450` | 7.0.12, `4f43011b96eb0636104cb3e433894cda98243626` | Compile-gated `BESPOKE_MHAC_QUALIFICATION`, default OFF; normal application/module setup with deterministic callbacks instead of hardware audio. |

Use Git with recursive-submodule access, Python 3.12, CMake and Ninja. **Windows
Bespoke builds require exactly x64 CPython 3.12.10** for the locked software
OpenGL provider and its pinned wheels. The hosted workflow uses that Windows
version and Python 3.12.16 on Linux, CMake 3.31.6 and Ninja 1.11.1.3; receipts
record actual local versions.
Live artifact acquisition additionally requires the GitHub CLI authenticated for
repository Actions read access. Credentials are used by acquisition, then removed
from the plugin process environment.

Windows requires an x64 Visual Studio C++ developer shell and Windows SDK.
The shared Element builder provisions the hash-pinned official Boost 1.87.0
source archive; it does not run an unpinned binary installer. Bespoke does not
need Boost. Both omit proprietary VST2/ASIO SDK integration in this first slice.
Bespoke additionally needs an actual OpenGL 3.2 context for its current native
initialization path. On Windows, the shared builder automatically builds the
[pinned Mesa softpipe provider](adapters/bespoke/windows-opengl-lock.json) from
source and installs its two runtime DLLs beside the instrumented executable.
This leaves the system OpenGL installation unchanged. The runner verifies the
actual loaded DLL paths and bytes and the native context; an unavailable context
produces BLOCKED evidence. The source build and its context checks must succeed
before this configuration can supply an application qualification result.

On Ubuntu 24.04, install the source-build and virtual-display dependencies,
then create and activate a Python environment from the repository root:

```sh
sudo apt-get update
sudo apt-get install -y --no-install-recommends build-essential pkg-config python3-venv \
  libboost-dev libasound2-dev libjack-jackd2-dev libfreetype6-dev libfontconfig1-dev \
  libx11-dev libxrandr-dev libxinerama-dev libxcursor-dev libxcomposite-dev \
  libxext-dev libxi-dev libxrender-dev libgl1-mesa-dev libglu1-mesa-dev \
  libcurl4-openssl-dev libusb-1.0-0-dev xvfb xauth openbox x11-utils \
  libxcb-util1 libxcb-cursor0 libxcb-xkb1 libxkbcommon-x11-0 \
  libglib2.0-0t64 libcairo2 libpangocairo-1.0-0 libpangoft2-1.0-0 libpango-1.0-0
python3 -m venv .venv
. .venv/bin/activate
python -m pip install cmake==3.31.6 ninja==1.11.1.3
```

Use the activated environment for the Linux commands below; in a new shell,
run `. .venv/bin/activate` again. This follows
[Ubuntu's Python environment guidance](https://documentation.ubuntu.com/ubuntu-for-developers/tutorials/python-use/).
The [candidate runtime inventory](reports/LINUX-DISTRIBUTION-RUNTIME.md) maps
the authenticated POLYPHONEME ELF imports to the complete Ubuntu runtime
package families and distinguishes static inspection from actual loading.

Use a fresh checkout of the reviewed infrastructure commit. The original MHAC
distribution source is specified separately in each manifest and need not equal
the infrastructure checkout. The host builder verifies upstream source and
dependencies, and limits nested JUCE bootstrap parallelism as well as the final
build. Lower `--jobs` for constrained machines; receipts record build outcomes
and preserve compiler failures.

## Local Windows execution

From the repository root, in an x64 developer PowerShell with GitHub CLI access:

```powershell
$qualification = 'tools/experimental/vst-host-qualification'
python -m unittest discover -s "$qualification/tests" -v
python "$qualification/orchestration/build_host.py" --host element --root .mhac-hosts/element --output host-evidence/element/host-build.json --jobs 2
python "$qualification/orchestration/campaign.py" --host element --platform windows-x64 --host-receipt host-evidence/element/host-build.json --request campaign-request.json --output host-evidence/element/campaign-001

python "$qualification/orchestration/build_host.py" --host bespoke --root .mhac-hosts/bespoke --output host-evidence/bespoke/host-build.json --jobs 2
python "$qualification/orchestration/campaign.py" --host bespoke --platform windows-x64 --host-receipt host-evidence/bespoke/host-build.json --request campaign-request.json --output host-evidence/bespoke/campaign-001
```

Every case output must be a new directory to prevent stale results. Choose
`campaign-002`, for example, when repeating a local campaign. Add
`--case golden-receipt-windows-48k-256-active-state` or
`--case freeze-socket-windows-48k-256-active-state` to run one of the declared
one-block state scenarios used by the accepted Element campaign-006 collection.
The original `--case golden-receipt-windows-48k-256` and
`--case freeze-socket-windows-48k-256` selectors retain the stopped-save scenarios;
both currently expose the actual Element parameter-restoration failure. A new
local result must independently establish its outcome.

An allowed host cache is reused only when source, dependencies, adapter, build policy,
toolchain and executable checks agree. A changed adapter rebuilds the host;
a changed MHAC distribution is a new manifest with new exact provenance.

## Local Linux execution

The same builder runs on Linux. For each host, use Xvfb/software rendering and
the real window-manager helper for the application stage. The helper preserves
the wrapped command and its acquisition environment, starts Openbox with isolated
settings, verifies the live manager and existing protocol atoms, and records
bounded cleanup. [Element campaign 009](reports/element/CAMPAIGN-009-LINUX-GRAPHICAL-FAILURE.md)
retains the actual zero-atom X11 failure under bare Xvfb and its source-supported
missing-window-manager diagnosis. Supplying this facility does not prove native
plugin-editor attachment or authored control interaction.

```sh
qualification=tools/experimental/vst-host-qualification
python -m unittest discover -s "$qualification/tests" -v
python -m unittest discover -s "$qualification/orchestration/graphical_tests" -v
python "$qualification/orchestration/build_host.py" --host element \
  --root .mhac-hosts/element --output host-evidence/element/host-build.json --jobs 2
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s '-screen 0 1440x900x24 +extension GLX' \
  python "$qualification/orchestration/linux_graphical_session.py" \
  --output host-evidence/element/startup-display-001 --timeout 180 -- \
  python "$qualification/orchestration/startup_probe.py" --host element \
  --host-receipt host-evidence/element/host-build.json --output host-evidence/element/startup-001
LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a -s '-screen 0 1440x900x24 +extension GLX' \
  python "$qualification/orchestration/linux_graphical_session.py" \
  --output host-evidence/element/campaign-display-001 --timeout 3600 -- \
  python "$qualification/orchestration/campaign.py" --host element --platform linux-x86_64 \
  --host-receipt host-evidence/element/host-build.json --request campaign-request.json \
  --output host-evidence/element/campaign-001
```

Use `bespoke` in place of `element` for the other host. Each run needs fresh
startup, campaign and graphical-session evidence directories; the helper refuses
to reuse a previous display receipt or replace an existing window manager.
Its `graphical-session.json`, WM/probe logs and wrapped-command log distinguish
environment readiness from application outcomes. The startup probe actually launches
the built application and checks its specific refusal of a deliberately missing
module. It consumes no MHAC distribution and earns no module-qualification or
negative-control credit. The campaign command now selects the exact authenticated
POLYPHONEME Linux distribution declared in campaign 009. It must instantiate
the real module and establish its own processing, parameter and native-project
results; any FAIL or BLOCKED outcome remains evidence. To select that case
explicitly, add `--case polyphoneme-default-score-linux-48k-256-active-state`.
Historical campaigns 1–8 remain BLOCKED for their original missing Linux input;
the new candidate does not change those receipts or establish broader Linux
catalogue eligibility. Windows payloads and replacement plugin builds cannot
substitute for the declared Linux binary.

## Replaying a preserved artifact

The acquisition and case tools accept `--archive` for the exact original Actions
ZIP and `--metadata` for the saved GitHub API metadata. An offline replay retains
all reviewed digest and identity checks but is labelled `saved-api-receipt`;
it is not described as a fresh server verification.

```powershell
python tools/experimental/vst-host-qualification/orchestration/run.py --host element --manifest tools/experimental/vst-host-qualification/fixtures/instruments/golden-receipt-windows-48k-256.json --host-receipt host-evidence/element/host-build.json --archive inputs/15268920483.zip --metadata inputs/github-metadata-15268920483.json --output host-evidence/element/offline-001
```

`inputs/` in this example is an owner-supplied location for the retained original
artifact and metadata, not a committed substitute binary. The runner rejects
wrong source, failed producer runs, wrong archive/bundle bytes, wrong native
architecture, stale adapter reports and substituted module paths.

## Native audition projects and evidence

A completed native SAVE phase emits `audition.els` or `audition.bsk` through the
actual native host serializer. A project can therefore exist even when its later
restoration fails; file existence is not qualification. The case also retains
`save/` and `restore/` reports/logs/WAV files,
actual parameter and graph observations, acquisition/build receipts, deliberate
negative controls, `result.json` and `junit.xml`. The campaign adds its own summary
and JUnit. Editor evidence distinguishes a native host generic parameter editor
from a plugin-owned custom editor.

The first saved audition graphs are Golden Receipt to stereo output and stereo
input through Freeze Socket to stereo output. The additional POLYPHONEME
candidate requests its built-in default score and a native MIDI-to-instrument
path, with no preset import or authored-text editing claim. The Bespoke instrument graph includes
a native playable keyboard module and note cable; scripted note delivery follows
that cable and is distinct from a physical key-click witness. Instrument/effect chains, parallel
paths and multiple instances remain successor coverage. A committed manifest
is a reproducible recipe; it is not mislabelled as an already saved native
project. The native projects come from execution and appear in case evidence.

Native projects refer to the authenticated absolute extracted module location.
For owner use, run locally in a stable directory and open the generated file in
the matching application revision. Moving a project to another machine requires
reacquiring the exact distribution and regenerating it at that location (or
performing an explicitly separate stock-host rescan/relink witness). CI absolute
paths are not presented as portable owner installations. Keep the original
project immutable for qualification; work from a copy for creative exploration.

The [Element campaign-006 native collection](projects/element/README.md) contains
the two actual saved projects whose declared active-state cases passed fresh
restoration, exact primary sample comparison and all four negative controls.
Its [complete execution evidence](reports/evidence/campaign-006/element-windows/campaign/)
also retains the original stopped-save failures. These are instrumented-host
results; stock-application opening and physical owner audition remain separate.

The earlier authentic Element Windows campaign-004 projects and specimens are
retained under [native evidence](reports/evidence/campaign-004/element-windows/campaign/).
Both saved single-plugin graphs produced audio and actual generic-editor
interaction, but their stopped-before-first-callback parameter restoration
failed. Treat them as inspectable adverse witnesses. Separately named
`*-active-state` fixtures declare one silent processing block before saving;
fresh restoration must show the saved parameters before any setup callback.
Their setup audio and exact native callback/MIDI counts are measured separately
from the 96,000-frame primary render. These cases never replace the original
stopped cases and do not establish continuation of transient DSP history.

## Hosted campaigns and adoption

The workflow defines Element/Linux, Element/Windows, Bespoke/Linux and
Bespoke/Windows independently. `fail-fast: false` preserves all lane outcomes.
On this draft branch, the PR caller compares fixed watched Git blob IDs at the
actual synchronize event's previous and current heads. It launches a campaign
only when the reviewed request or relevant workflow changed in that update;
missing or malformed prior-head evidence fails closed. Change the request's
sequence to request another campaign. Documentation/evidence-only updates keep
a SKIP admission receipt instead of repeating the native matrix. An admitted
request invokes the same-commit reusable workflow and passes the literal PR head
as its infrastructure checkout. Both caller and qualification
workflow request only contents/actions read permissions. The completed one-time
write-scoped cache cleanup is removed from the reusable interface; its code,
tests and actual receipts remain historical evidence. Workflow dispatch is also
defined; its future default-branch availability is not presumed before merge.

Evidence uploads exclude the downloaded plugin archives/extraction and host
executables. Element build caches retain source, recursive dependencies, notices and
the exact external adapter/build recipes alongside cached executables. Bespoke
cache publication is BLOCKED pending clarification of redistribution rights for
its bundled Franklin Gothic fonts; owner-local source builds and execution
remain available. Campaign 005's [scoped retirement receipt](reports/evidence/campaign-005/cache-retirement/)
verified removal of this mission's two earlier Bespoke caches while preserving
the Element caches. Build caches are not binary audition downloads. Source-linked licensing inventories are in the
adapter documents: Element's JUCE 8 pin uses the AGPLv3 route, Bespoke's JUCE 7
pin the GPLv3 route, with separate dependency notices. Any future modified-host
binary delivery needs a complete corresponding-source and licensing package.

Keep the gates opt-in until repeatable real cases, deliberate adverse controls,
all required platform inputs and independent review demonstrate reliability.
Neither a green subset nor a successful scanner closes M0–M3. The remaining
stock-application, graphical speech editing and physical listening witnesses
must keep their own explicit outcomes.
