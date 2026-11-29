# Element campaign 007 — independent evidence review

**Disposition: the two declared active-state Windows cases reproduce campaign 006. The complete Element module campaign remains FAIL/HOLD because both original stopped-save cases still fail fresh restoration.**

This review concerns the instrumented Element application and the exact frozen #819 Windows distribution used as an infrastructure witness. It authorizes no catalogue promotion, mainline merge, release, stock-application acceptance or physical owner audition.

## Evidence and provenance

The independent inspection ran successfully in a separate read-only CI job after the local executor became unavailable. It downloaded the exact completed artifacts through authenticated GitHub metadata, recomputed their ZIP digests and safely inspected bounded members without extracting or executing a host, plugin or archive payload. The inspector's consistency PASS describes the evidence; it does not change the target campaign's failure.

| Item | Exact identity |
|---|---|
| Target implementation | `1f8418b074e70e0f26278789d109d5e9aa6272e6` |
| Target run / Element Windows job | [46289075343 / 141428285985](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46289075343/job/141428285985) |
| Target artifact | [15321762267](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46289075343/artifacts/15321762267), 1,336,397 bytes |
| Target artifact SHA-256 | `b99a56d5cf4907bcf2d10c3e891cb122013bc8f703aa8f82691223ee19f2ba4c` |
| Inspector implementation | `264420a7a3664ec2294ad32181b27f157ec49fed` |
| Inspector run / job | [46292163450 / 141437968662](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163450/job/141437968662) |
| Inspector evidence artifact | [15322078977](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46292163450/artifacts/15322078977), server-declared 2,285,018 bytes and SHA-256 `217950a2dbdb44a7f1cecb5e8f1bef4d4a0748bebbc3289cd8502e9a6673830e` |
| Executed independent audit source blob | `ba10c52ed80427ad4105e577a4d62a3cf84109f4` |
| Element source SHA / tree | `b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac` / `43549483a09e5cd925e7aeeaeb6d2ad134c92164` |
| Actual Windows executable SHA-256 | `e2e2daa8413e0960d58293288440b65ab435bb3cd1493c52e78224de29bf26de` |

The actual host receipt records `cache_reused: false`. The source, five recursive/external dependency pins, adapter bytes and generated qualification source-copy hashes match the reviewed campaign-006 baseline. The new executable is separately identified above.

The inspector retained the complete original input ZIPs, exact selected UTF-8 reports/logs/XML and its machine-readable findings. The Element audit indexed 67 accessed members by SHA-256 and byte size and checked 16 distinct actual invocation nonces. Its JSON is `element-windows/independent-element-audit.json` inside the inspection artifact. Binary WAV, native session and PNG evidence remains in the preserved original ZIP.

## Actual case outcomes

| Reviewed case | Native save | Native fresh restore | Actual case status |
|---|---|---|---|
| Golden Receipt, original stopped save | PASS | FAIL: initial parameters differ | FAIL |
| Freeze Socket, original stopped save | PASS | FAIL: initial parameters differ | FAIL |
| Golden Receipt, declared one-block active state | PASS | PASS | PASS, including four deliberate refusals |
| Freeze Socket, declared one-block active state | PASS | PASS | PASS, including four deliberate refusals |

The original failures are unchanged. Golden Receipt restores Span (ID 202) at approximately 0.4 and Gain (ID 204) at approximately 0.7 instead of 0.5. Freeze Socket retains mismatches for Depth (101), Mix (102), Step A (105), Step B (106) and Step D (108). Complete observed parameter inventories are preserved before the assertion. Neither failed restore gains audio or editor qualification.

Independent decoding of the host-written component-state inspection XML reproduces the original stopped snapshots. Active snapshots contain all configured values. This is consistent with the previously reviewed frozen processor-state bridge: queued controller edits only reach the persisted processor snapshot after processing. No frozen plugin code, parameter identity or original stopped fixture changed.

## Independent processing, state and editor checks

For each successful active phase, the audit checks the full actual parameter inventory before any callback, the literal stage order, continuously armed callback counters from zero to one, and the separate setup WAV. That declared setup contains exactly 256 stereo frames at 48 kHz, one actual native callback, zero input peak, zero native MIDI events, zero stimulus parameter events and entirely finite zero samples.

The main render then observes 375 actual plugin callbacks and 96,000 stereo frames. Golden Receipt receives six native MIDI events; Freeze Socket receives none. The primary float samples match exactly between save and fresh restore, with maximum absolute difference **0.0** for both active cases. The complete primary WAV bytes also match campaign 006:

| Case specimen | Independently measured RMS | Peak | SHA-256, unchanged from campaign 006 |
|---|---:|---:|---|
| Golden Receipt, stopped save and both active phases | 0.006726826942893022 | 0.03938128426671028 | `910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024` |
| Freeze Socket, original stopped save | 0.0621681984595399 | 0.10000000149011612 | `a8fa096579219e1afd5cc88bb8ced2fc554346b77c2cae91bbd49da8f1f3e57a` |
| Freeze Socket, both active phases | 0.06218820451246941 | 0.10000000149011612 | `421795875afbb0bae9a0020e02cf5190d31e038cb5f3cadc64e755b8bc81c276` |

The audit independently parses RIFF/IEEE-float framing, byte counts, dimensions, finite samples, RMS and peak; it imports no common qualification validator. It also checks actual runtime processor/controller CIDs, complete ordered parameter identities, the exact bundle or declared inner binary path, native topology, enabled/non-bypassed processing evidence and post-render automation values. Golden Gain ends at approximately 0.6; Freeze Rate ends at approximately 0.7.

The newly generated active native sessions have these hashes:

- Golden Receipt: `373fead3025befe9f32c288c924183dd86a4fde9f0e705747f92ebe5d84192f8`.
- Freeze Socket: `1a909fafcf8f78d51c4c4e48668516b0c31cf8b123d929f38c6b6cfa01d36f3b`.

Each final archived native file agrees with both its save-time and restore-time receipt hashes. This corroborates immutability across restoration using the original phase-time receipts; an archive inspector cannot independently observe an earlier filesystem. Native session hashes need not match a different campaign because newly generated session identities differ. The decoded component values, topology and audio observations do match.

Actual generic Element editor creation, control change/observation/restoration and closure are recorded after all core state/audio observations. The inspector validates their reported ordering, control values and saved PNG bytes/header. It does not infer human visual acceptance from an image header. The frozen plugins have no custom editor: custom-plugin-editor status remains SKIP. Campaign-006 screenshots were separately visually inspected in the earlier review.

## Deliberate failures and retained limits

Each active case executes the following actual native refusals. All eight invocations returned structured FAIL with exit code 1 and the expected specific diagnostic; the control result PASS means that the refusal behaved as declared.

| Control | Actual diagnostic |
|---|---|
| Missing module | `Exact extracted module path does not exist` |
| Wrong class | `Actual instantiated VST3 processor CID mismatch` |
| Malformed state | `Malformed or incompatible native Element session` |
| No signal | `Output RMS below case-specific lower bound` |

Both no-signal controls preserve their measured WAVs: 96,000 finite stereo frames, 375 actual callbacks, zero MIDI events, zero RMS and zero peak. Crashes, timeouts, absent reports and successful scans do not receive negative-control credit.

The actual Windows job ran 42 common tests and seven provider tests, all passing with zero skips; the dangling-destination symlink test executed successfully. Its token permission block reports Actions, Contents and Metadata read access.

The Element Linux campaign-007 source build passed, and its separately labelled executable startup probe returned the exact missing-module refusal before Element Context construction. Linux module qualification remains BLOCKED because no admitted Linux MHAC distribution exists. That startup probe consumes no distribution and earns no plugin, deliberate-control or milestone credit.

This review covers single-plugin native graphs and the declared source-specific one-block state scenario. It does not close broad M0/M1/M2/M3 requirements, instrument-to-effect chains, parallel/multiple-instance graphs, speech stopped-editing state, other layouts/rates, stock-application opening, complete transient DSP-history continuation or physical audition. Existing frozen package HOLD and mergedown authority remain intact.

## Owner-command review

Four concrete documentation mismatches were corrected in the top-level qualification README, originally diff-checked locally and then recovered byte-for-byte as Git blob `c983e471648943a790740ed6196045b873a3b75d`. They are published in inspector commit `264420a7a3664ec2294ad32181b27f157ec49fed`:

- Windows Bespoke requires exactly x64 CPython 3.12.10 for the locked source-built Mesa provider. The shared builder's automatic app-local provider behavior and actual context checks are explicit.
- Local Linux instructions now include the bounded Xvfb startup probe before the separately BLOCKED artifact campaign; those outcomes cannot be conflated.
- Individual-case examples include both active-state selectors for regenerating the accepted Element collection and retain the original stopped selectors as known adverse cases.
- Native project guidance links the actual campaign-006 accepted collection and complete evidence while retaining the historical campaign-004 stopped-state failures.

The relative `--request campaign-request.json` argument is correct: the campaign runner resolves it against the qualification root. The committed native project's absolute CI paths remain evidence paths; owners regenerate projects locally using the same authenticated distribution. Stock application and physical audition witnesses remain separate.
