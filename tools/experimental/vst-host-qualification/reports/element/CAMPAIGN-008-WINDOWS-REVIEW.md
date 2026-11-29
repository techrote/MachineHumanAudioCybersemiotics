# Element campaign 008 — independent Windows evidence review

## Disposition

The authenticated artifact audit is **consistent**, while the actual Element Windows module campaign remains **FAIL / HOLD**. Golden Receipt and Freeze Socket each retain the original stopped-save restoration failure. Their separately declared one-silent-block active-state cases pass native save, fresh-process restore, deterministic processing, generic host-editor interaction and all four deliberate controls.

No adapter code or acceptance criteria changed for this campaign. No stock-application, native custom-plugin editor, catalogue promotion or owner listening acceptance is claimed.

## Exact evidence and inspection

| Identity | Value |
|---|---|
| Target implementation | bcb255c7ae1ad5a862f35d6ed60459a70fd80ed8 |
| Target tree | 730cad9a5ccb6dbc95631d734b25063dd16b2a88 |
| Host campaign run | 46294286126 |
| Element Windows job | 141444717681 |
| Element Windows artifact | 15322504702 |
| Original ZIP byte size | 1,329,652 |
| Original ZIP SHA-256 | 4f6a7f29c39afbf662bbf54705b772d1fc4b9605934556697096836ba879554d |
| Corrected evidence-inspection implementation | 1bb01ff70aad3fd08aaebcd3379be2529982da35 |
| Corrected evidence-inspection run / job | 46299303091 / 141460306898 |
| Frozen independent auditor Git blob | 83d0b3bcffcbf9da6b7d4c82e55803d3ac549be0 |
| Independent input members / native invocations | 67 / 16 |

The read-only inspector authenticated the target run, head, job, artifact metadata and complete ZIP digest, then performed bounded member safety and CRC checks before the independent auditor read the evidence. The corrected inspection completed successfully. Its actual log contains 75 structured records: 68 raw text records, one bounded log tail, four lane findings, one independent Element audit and one summary.

I independently read the completed audit output and the actual receipt records through the GitHub connector. WAV parsing and native-state decoding ran in the isolated read-only inspection job; the unavailable interactive executor was not used or represented as recovered. The original binary WAV and native project members remain in the authenticated original archive.

[Target host job](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46294286126/job/141444717681) · [Completed inspection job](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303091/job/141460306898)

## Per-case native results

| Exact case | Save | Fresh restore | Case status | Independently observed result |
|---|---|---|---|---|
| golden-receipt-windows-48k-256 | PASS | FAIL | FAIL | IDs 202 and 204 restore the retained processor defaults instead of the configured 0.5 values |
| freeze-socket-windows-48k-256 | PASS | FAIL | FAIL | IDs 101, 102, 105, 106 and 108 restore the retained processor defaults |
| golden-receipt-windows-48k-256-active-state | PASS | PASS | PASS | Full pre-callback parameters match; primary samples equal across the two processes; four exact native refusals |
| freeze-socket-windows-48k-256-active-state | PASS | PASS | PASS | Full pre-callback parameters match; primary samples equal across the two processes; four exact native refusals |

For every active phase, the setup witness records actual instance call count zero before parameter observation, one after the declared silent callback, 256 processed frames, zero observed native input MIDI events and zero stimulus parameter events. The separate setup specimen is finite stereo float32 at 48 kHz with exactly zero RMS and peak. Save records initial-parameter verification, silent callback, native save, then primary render. Restore records native load, restored-parameter verification, silent callback, then primary render.

The setup WAV SHA-256 is 34c1595598f81d58a52c50a9b350f53930f899b9f1000bc0ee1406175ccc39a1. All primary renders record 375 actual plugin process callbacks and 96,000 processed frames. Golden Receipt records six actual native MIDI events; Freeze Socket records zero.

The original stopped cases contain no setup callback or restoration render. Their retained restored values are independently visible before the parameter gate fails:

- Golden Receipt: ID 202 = 0.399999976158142 and ID 204 = 0.699999988079071; both expected 0.5.
- Freeze Socket: ID 101 = 0.800000011920929 (expected 0.5), ID 102 = 1 (expected 0.5), ID 105 = 1 (expected 0.25), ID 106 = 0.25 (expected 0.5), and ID 108 = 0.100000001490116 (expected 1).

No negative-control credit is assigned to either failed stopped case.

## Audio, native projects and editor scope

| Primary specimen | RMS | Peak | Exact SHA-256 |
|---|---:|---:|---|
| Golden Receipt, original save and both active phases | 0.006726826942893022 | 0.03938128426671028 | 910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024 |
| Freeze Socket, original stopped save | 0.0621681984595399 | 0.10000000149011612 | a8fa096579219e1afd5cc88bb8ced2fc554346b77c2cae91bbd49da8f1f3e57a |
| Freeze Socket, both active phases | 0.06218820451246941 | 0.10000000149011612 | 421795875afbb0bae9a0020e02cf5190d31e038cb5f3cadc64e755b8bc81c276 |

Every listed specimen matches the frozen campaign-006 exact WAV baseline and the already audited campaign-007 result. The independent RIFF parser checks framing, stereo 48 kHz IEEE float32 layout, sample count, finite samples, RMS, peak and SHA-256. Both active save/restore comparisons have maximum absolute sample difference **0**, and exact float-sample equality is true.

The final active native projects independently hash to:

- Golden Receipt: cf5584bb9ca82831aaef38abedf6a29c45e1e8278b626680dc12bf480b59bbbe.
- Freeze Socket: 085decbd4b7950adf6a12619af8b006aad08e0f42f45f133a9591ef776db4312.

Each hash agrees with both save-time and restore-time receipts. Complete project bytes differ between campaigns because native session metadata includes fresh identifiers; the independently decoded component state and primary audio reproduce the frozen baseline. Golden Receipt's active decoded component values are [0, 0, 0.5, 0.5, 0.5]. Freeze Socket's are [0.5, 0.5, 0.5, 0, 0, 0.25, 0.5, 0.75, 1, 0]. Each native state has the expected IComponent-only section. The independent decoder reads the component from the host-written inspection XML; it does not claim to reimplement the complete native ValueTree serializer.

Actual generic Element editor slider mutation and restoration occur after all core state/audio observations. The plugins have no custom editor in this frozen catalogue. Custom-plugin editor status remains SKIP. PNG bytes and bounded dimensions were inspected by the audit; no human visual or physical interaction acceptance is inferred.

## Deliberate controls and cache receipt correction

Each active case executes four fresh isolated native processes and preserves the intended exit code 1 and exact diagnostic:

| Control | Exact native diagnostic |
|---|---|
| Missing module | Exact extracted module path does not exist |
| Incorrect processor CID | Actual instantiated VST3 processor CID mismatch |
| Malformed native state | Malformed or incompatible native Element session |
| No signal | Output RMS below case-specific lower bound |

All eight control receipts are PASS as tests of their intended rejection, with the actual native report remaining FAIL. No-signal controls retain real zero-valued setup and primary specimens; hangs or unrelated crashes receive no rejection credit.

The first exact campaign-008 inspection stopped before the independent case audit because it required a standalone adapter-build-receipt.json. Actual cache hits legitimately retain the complete historical adapter receipt inside host-build.json and return before copying a new standalone file. The correction preserves that observed absence. It verifies the exact reviewed executable, source, adapter-file and generated-override hashes, the bare cache digest, six clean pinned host/dependency checkout receipts and a real successful historical build process. Its reviewed target is bcb255c7, not the newer inspector implementation.

The actual Windows executable hash remains e2e2daa8413e0960d58293288440b65ab435bb3cd1493c52e78224de29bf26de, with cache digest a3bc48aefbcdba5df941bcb5db6496e92f49dec225f60e938c2cef0413c2170e. The corrected inspector's seven cache-boundary regressions run successfully before artifact inspection. Native Windows campaign-008 logs separately show 42 common tests and nine provider tests passing with zero skips; the Windows symlink probe executes.

Element Linux's authenticated cache/startup evidence also remains consistent, but its campaign-008 module qualification remains BLOCKED because that exact request had no admitted Linux distribution. The separately admitted #837 POLYPHONEME input belongs to campaign 009 and does not retroactively change campaign 008.
