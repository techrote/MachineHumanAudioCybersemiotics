# Element Windows campaign 009 — independent native-evidence review

**Disposition: Draft/HOLD.** The independent evidence audit passed. The native campaign remains **FAIL** because the original two stopped-save cases still fail restoration. The additional POLYPHONEME case completed its declared functional checks; custom native editor attachment, authored control interaction and overall M1 remain **BLOCKED**.

## Exact evidence origin

| Field | Observed identity |
|---|---|
| Native implementation | 1bb01ff70aad3fd08aaebcd3379be2529982da35 |
| Native tree | a6e210aee713ad436eb1d22067fe7cbd0e6cfdc0 |
| Native run / Windows job | [46299303099 / 141460596249](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303099/job/141460596249) |
| Original artifact | 15325793506, 2,097,247 bytes |
| Original artifact SHA-256 | 625baf77dc0ce6918da70a9de8575b412f0167933505de6f305e138a61112dfc |
| Read-only inspector implementation | 39f12ab6e61aad5d1a8c4aa6421e409bc0d0ace7 |
| Inspection run / job | [46303170257 / 141472467310](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46303170257/job/141472467310) |
| Separate Element9 auditor | d56e4ef082d6cc837c485baa062c5aea46077c34 |
| Frozen 7/8 helper auditor | 83d0b3bcffcbf9da6b7d4c82e55803d3ac549be0 |

The actual diagnostic emitted 88 structured records: 85 complete raw text records, one compiler-log tail, one independent Element audit and one completed-lane summary. The audit consumed 95 exact named archive members and checked 22 distinct native invocation identities. Its consistency status is PASS with no failures. Original ZIP bytes and per-member hashes remain independently inspectable through the diagnostic artifact.

The native Windows job ran 42 common and 11 provider tests, all passing with no skips. The read-only diagnostic separately executed 10 admission tests, 7 archive/diagnostic boundary tests and 9 independent Element-audit tests, all passing with no skips. Its authentication and parser success does not replace native case outcomes.

## Historical outcomes remain unchanged

| Case | Native outcome | Independently checked result |
|---|---|---|
| Golden Receipt stopped save | FAIL | Fresh restore retains the source-default component values for IDs 202 and 204 instead of configured 0.5. |
| Freeze Socket stopped save | FAIL | Fresh restore retains defaults for IDs 101, 102, 105, 106 and 108. |
| Golden Receipt explicit active state | PASS | One silent setup callback, fresh native restoration, exact primary audio, four intended negative refusals. |
| Freeze Socket explicit active state | PASS | One silent setup callback, fresh native restoration, exact primary audio, four intended negative refusals. |
| POLYPHONEME default-score active state | Functional PASS; editor/M1 BLOCKED | Native state/parameters/audio and four negative controls pass; custom wrapper lifecycle is observed within the stated limits. |

The Golden primary WAV remains **910fbf74184c7b05b70f4e715b196d404b2876f1cb991405b07cafbc3f05b024**.
Freeze stopped-save WAV remains **a8fa096579219e1afd5cc88bb8ced2fc554346b77c2cae91bbd49da8f1f3e57a**;
Freeze active-state WAV remains **421795875afbb0bae9a0020e02cf5190d31e038cb5f3cadc64e755b8bc81c276**.
These match the frozen campaign006 references exactly. Each active save/restore pair has maximum absolute sample difference zero. The frozen cases and their acceptance boundaries were not changed.

## POLYPHONEME native functional result

The artifact-acquisition receipt binds the genuine Windows distribution to source **b0ad3689c256aea4c210af00354d8dcb99e5263d**, its exact tree, producer run and artifact, the outer and inner archive hashes, complete bundle payload hashes and the case-specific extracted path. The independent auditor cross-checks that path against both positive runtime cases and each actual loaded path. Live producer metadata is completed/success; admission remains infrastructure-witness-only with promotion false.

Both fresh processes observe processor CID **83E0A7C1F9B54D62A149EC7D40A3D8B6** and controller CID **2D6BE914715C48AD91FEA2B7C08356E2** from the loaded instance. The four stable parameter IDs/names match the fixture. Before any native callback, both save and fresh restore observe gain **0.600000023841858** and the other three normalized values zero. No requested values are reapplied to the restored instance.

Save order is initial-parameter verification, one silent native callback, native session save, then primary rendering. Restore order is native session load, restored-parameter verification, the declared silent callback, then primary rendering. Setup counters independently report zero before and one afterward, with 256 processed frames, zero input MIDI and no parameter events. The separate setup WAV is finite, stereo, exactly zero, and has SHA-256 **34c1595598f81d58a52c50a9b350f53930f899b9f1000bc0ee1406175ccc39a1**.

Each primary render observes 375 actual plugin callbacks, 96,000 processed frames and six native MIDI input events. The block-aligned gain event leaves the runtime gain at **0.400000005960464**. The independently parsed specimens are IEEE float32 stereo at 48 kHz, containing 192,000 finite samples:

| Measurement | Save | Fresh restore |
|---|---:|---:|
| Frames | 96,000 | 96,000 |
| RMS | 0.0022505825929826167 | 0.0022505825929826167 |
| Peak | 0.016681190580129623 | 0.016681190580129623 |
| Native MIDI events | 6 | 6 |
| Input peak | 0 | 0 |

Both primary WAV files have SHA-256 **a3600a14f681611274a8d90bdb3c43fc8f5f72bcedfccac058ea40f87a436a9e**.
Their independently compared float samples are identical; maximum absolute difference is zero. Cross-platform bit identity was not required.

## Native session and source-default authored state

The actual 2,779-byte native audition.els has SHA-256 **5107eaa5748f861d44b902cc84b9fdce8127bf8622f62971610596e8157105d2**. Final archived bytes match both save-time and restore-time immutable-session receipts. Inspection XML SHA-256 is **c33c14a52156aff1b39f9b909541f2ee8feef92dee801740e3c1d3029f8fad39**.

The independently decoded IComponent section uses FV01, component hash **a51a993e55a4969ee8e3f91259a53d23e78aefcc38c28110c851f9b49deae3a4**, with parameter values [0.6000000238418579, 0, 0, 0]. Its PP01 authored-state generation is 1, hash **a68e7374ea03e869f0fd95fc78dec8f006408d59ac9676b9ef494999e7989282**. All eight PH02 default phrases, phone sequences, durations, stress/pitch defaults and lane patch/delay values match the independently reviewed pinned source.

This decoder reads the component from the host-written inspection XML and hashes the native .els. It does not claim to reimplement Element's entire gzip ValueTree codec. The fresh native restore is the actual application witness. The scope is source-default authored score plus native parameter reconstruction; it does not qualify authored score mutation, preset import or continuation of transient voices/cursors.

## Deliberate refusals and editor boundary

All four independently checked negative controls exit with code 1 and retain their intended refusal:

| Control | Exact native refusal |
|---|---|
| Missing module | Exact extracted module path does not exist |
| Wrong class | Actual instantiated VST3 processor CID mismatch |
| Malformed state | Malformed or incompatible native Element session |
| No signal | Output RMS below case-specific lower bound |

The no-signal control still reports actual processing and retains its independently measured zero specimen, SHA-256 **38b34d0eb3938b996004335fe2826e7d36ec0b80d3ce81268c2b8b0391534c94**. A silent bypass or scanner-only success was not accepted.

Both Poly phases exercise Element's returned editor wrapper through creation, visibility, focus/repaint and removal. The actual wrapper snapshot is 1,040 × 745, 2,348 bytes, SHA-256 **1858211d8b1033d9752dd510e720fea3f55d4ea16434d38900efb6480deb081c**. Snapshot bytes/header do not prove native child pixels. The report correctly preserves native attachment and authored control interaction as BLOCKED because JUCE's private IPlugView attachment result is not observed.

This is instrumented application qualification for one plugin and its native graph. It is not a stock Element run, multi-plugin chain qualification, full note-ownership proof, owner visual acceptance or physical listening acceptance. The Linux9 partial waveform has the same authenticated primary hash, but that process failed at X11 editor creation and has no successful phase/restoration receipt; it remains a distinct failed lane.
