# Element local native build and adverse evidence

This directory records **a native Linux host build and bounded refusal
diagnostics**, not successful Linux MHAC plugin hosting. No eligible Linux MHAC
distribution was available. Graphical execution was separately blocked by the
executor's refusal to create an X11 Unix socket. The hosted CI lanes remain the
authority for their own platform results.

## Results and exact scope

| Observation | Result | Evidence |
|---|---|---|
| Pinned Element/JUCE native adapter build before the exact runtime-path correction | PASS after a source-preserving retry, with GCC Release/O3 unchanged | [Successful raw receipt](build-receipt.json), [local toolchain](local-toolchain.json) |
| Initial final-stage GCC compilation | OOM-killed; retained rather than hidden by the successful retry | [Compiler excerpt](gcc-oom-before-successful-retry.log) |
| Missing supplied module | Correct structured refusal, exit 1 | [After-fix diagnostics](smoke-after-modal-fix.json) |
| Reusable no-artifact startup probe | PASS for the exact executable refusal only; module qualification remains BLOCKED | [Startup diagnostic](startup-probe.json), [JUnit with separate skipped module qualification](startup-probe-junit.xml) |
| Authentic Windows bundle supplied to Linux adapter, before failure-UI correction | FAIL: native instantiation failed, then failure dialog crashed without a display; exit -11 and no final report | [Original diagnostic result](smoke-before-modal-fix.json), [original stdout](foreign-platform-before-modal-fix.log) |
| Same foreign-platform diagnostic after correction | Correct structured refusal, exit 1; discovery PASS, identity/processing BLOCKED, overall FAIL | [After-fix diagnostics](smoke-after-modal-fix.json), [native failure log](foreign-platform-after-modal-fix.log) |
| Xvfb graphical facilities | BLOCKED: `socket(AF_UNIX, SOCK_STREAM)` returned `EPERM` | [Blocker receipt](xvfb-blocked.json), [server log](xvfb-blocked.log) |
| Untracked compilable host source | Correct refusal before CMake configure; probe removed and pristine source rechecked | [Source provenance negative](untracked-source-refusal.json) |
| Exact runtime-path correction | Adapter API compilation PASS; subsequent full local receipt refresh was OOM-killed in unchanged generated graphbuilder code. No newer complete local binary claimed. | [Later refresh outcome](path-fix-local-refresh-oom.json), [compiler excerpt](path-fix-local-refresh-oom.log) |
| Explicit active-state scenario and native MIDI-input observer | Native main translation unit compiled with Release flags; regenerated graph seam passed syntax/API compilation. This is not a full updated binary or runtime result. | [API receipt](mhac-active-state-api-check.json), [compiler/configure log](mhac-active-state-api-check.log) |

The successful native build receipt pins Element
`b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac`, its source tree, all recursive
dependencies, build options, executable SHA-256, adapter input hashes and the
three generated source-copy hashes. It is the actual builder output, not a
reconstructed success assertion. [The prior executable identity](prior-executable-identity.json)
identifies the binary used for the original crash; its earlier complete raw
receipt was superseded by the successful corrective rebuild.

After a Windows campaign exposed JUCE's inner-binary runtime path, the corrected
path guard compiled against the actual pinned APIs. A subsequent full local
rebuild attempt hit another compiler OOM while recompiling unchanged generated
graphbuilder source. The earlier successful binary and its receipts remain
historical evidence; the hosted campaign must establish the corrected adapter's
complete per-platform build and runtime result.

## What the adverse diagnostic established

The diagnostic used the exact frozen Windows distribution, with the reviewed
archive and complete Golden Receipt bundle payload checked before and after
execution. The normal common runner correctly rejects a Windows distribution
on Linux before launch. This diagnostic intentionally called the adapter
directly to test refusal at the native host boundary; it cannot establish
cross-platform plugin compatibility or Linux package eligibility.

The native VST3 discovery path could read a class description from the bundle's
module metadata. Native instantiation then failed because the bundle contained
no usable Linux module. This demonstrates why successful discovery cannot be
treated as successful hosting. The original native failure alert caused an
unattended graphical crash. The corrective extension compiles a copy of
Element's `GraphManager` with only its failure alert redirected to logging when
the qualification isolation variable is present. Native failure remains a
failure: no fallback instance is supplied, and identity and processing do not
pass. The unmodified stock application keeps its original behavior.

The `PASS` in `smoke-after-modal-fix.json` means only that both deliberately
invalid inputs produced their precise expected structured refusal. It is not
a successful plugin case, a stock-application result, a graphical result, a
milestone completion, or human listening acceptance.

The reusable [startup probe](../../orchestration/startup_probe.py) separately
verifies the host receipt, actual executable, isolated invocation, matching
nonce and exact native refusal diagnostic/exit code. Its Element result covers
the console entry point and JUCE initialization before native `Context`
construction. Its Bespoke counterpart reaches the real application's startup
and graphical initialization before the missing-module check. Neither consumes
an artifact, and neither earns a negative-control credit without a successful
positive hosting baseline.

## State and provenance review corrections

Optional editor-control mutation now occurs **after** native saving and all
audio/state observations in both processes. Editing controls before both
renders could reset opaque plugin state and conceal failed restoration. The
correction preserves stopped-host save semantics: it adds no warm-up processing
and does not reassign restored parameters.

The native callback observer counts only completed calls for the exact loaded
plugin instance in Element's graph renderer. It records actual callback frame
counts and excludes the native bypass path. The parameter inventory must match
the complete expected count and order. Build validation rejects modified,
untracked and ignored checkout inputs, because Element's recursive source
discovery could otherwise compile an extra file without changing Git HEAD or
tree identity.

Absolute paths in these local receipts identify the original diagnostic
workspace. They are provenance records, not portable owner project paths. The
normal owner workflow regenerates projects and specimens from the same reviewed
artifact in a new local qualification directory.

## Windows stopped-state diagnosis

[The decoded campaign-4 receipt](campaign4-stopped-state-diagnosis.json) records
an independent inspection of actual hosted Windows evidence from artifact
`15317584837`. Both native save phases passed identity, parameter manipulation,
375 actual processing callbacks, 96,000 rendered frames and generic editor
interaction. Both fresh-process restores failed before rendering.

The saved `.els` state contains only an `IComponent` section. Decoding the
component bytes reveals the frozen processor defaults, which differ from the
successfully observed controller edits for Golden Receipt parameters 202/204
and Freeze Socket parameters 101/102/105/106/108. The exact frozen sources
consume queued edits and publish their state bridge during `process()`, while
`getState()` saves that bridge. Their controllers supply no separate state
payload. The receipt preserves the native project, XML, reports and WAV hashes,
decoded parameter values, source authorities and the limits of this diagnosis.

The original stopped-save fixtures remain unchanged and failing. Separately
named active-state fixtures declare exactly one silent callback before saving,
with a separate waveform, observed native MIDI count, callback/frame counters
and operation order. A fresh restore must verify parameters before its own
declared callback. The current local API check does not establish that those
new runtime cases pass; their hosted campaign and independent audio comparison
remain decisive.
