# Element specialist independent review

Disposition: **Draft/HOLD**. This is source and gate review with separately
labelled local negative evidence. It does not substitute for the actual Windows
campaign or admit a missing Linux distribution.

## Reviewed surfaces

The review covered the real Bespoke `VSTPlugin`/`ModularSynth` integration,
runtime VST3 identity observation, native save/restore ordering, actual callback
observers, deterministic input generation, parameter inventory, native patch
inventory, editor timing, and the common runner's phase, report, waveform and
provenance gates. Relevant implementation sources are
[Bespoke's adapter](../adapters/bespoke/MHACQualification.cpp),
[its compile-gated upstream patch](../adapters/bespoke/upstream.patch),
[the Element adapter](../adapters/element/main.cpp),
[the common runner](../orchestration/run.py), and
[the host builder](../orchestration/build_host.py).

## Findings and corrections

| Finding | Consequence | Correction or current disposition |
|---|---|---|
| Nonzero effect input could survive native bypass | Signal energy alone would not prove plugin processing | Both integrations now observe actual native plugin callback returns and require exact counts. Element also checks graph/node enablement, mute, bypass, suspension and oversampling. |
| Bespoke initially inferred processed frames from requested block size | A host buffer-size mismatch could be mislabeled as an observed frame count | Bespoke added a separate actual frame accumulator using the processed buffer length. |
| Expected parameter subset accepted by direct adapter | Extra/reordered parameters could evade direct identity checks | Both adapters require complete count/order, in addition to the common runner's exact identity comparison. |
| Different seeded-noise generators | Equal seeds would describe different cross-host stimuli | Both adapters use xorshift32 with shifts 13, 17 and 5 and zero seed mapped to one. |
| Editor mutation before native state/audio observations | A UI edit could reset hidden state identically in both processes and mask restoration failure | Both integrations now defer optional editor interactions until core native-state and audio observations are complete. |
| Bespoke patch inventory initially filtered to selected module names | Unexpected saved modules could be omitted from topology evidence | The adapter checks the complete serializable patch and records the full application module inventory separately. |
| Optional editor request initially ignored by Bespoke | A case could execute an undeclared graphical action | `exercise_editor: false` now produces SKIP before opening the editor. |
| Element failed-instantiation alert required graphics | A real native refusal crashed instead of producing structured negative evidence | Qualification-only generated GraphManager source suppresses that alert and retains the native failure. Both original and corrected outcomes are preserved in [local evidence](element-local-20261129/README.md). |
| One settings/cache root shared across fresh processes | Plugin user preferences could imitate native-project restoration | Reported to orchestration specialist; requested separate save, restore and negative-control roots, sharing only the exact module and native project. |
| Restore WAV permitted anywhere within the case output root | A fresh report could reuse the save waveform and imitate audio restoration | Reported to orchestration specialist; requested phase-specific waveform confinement and a focused regression. |
| Cached source content and untracked compile inputs insufficiently checked | Git SHA/tree receipts could disagree with actual build inputs or retained corresponding source | Element now rejects modified/untracked/ignored checkout inputs; an actual untracked `.cpp` refusal was exercised. Wrapper cache-source revalidation was assigned to the orchestration specialist. |

The last three framework findings must be judged against their subsequent
implementation and regression results. Their identification alone is not a
claim of completed runtime validation.

Runtime processor/controller IDs are obtained from the actual instantiated VST3
client, not copied from `moduleinfo.json`. Both adapters reconstruct native
state without applying the requested initial settings in the restore process.
This is a sound source-level basis for the intended witnesses. It still needs
actual positive platform campaigns: compilation and source inspection cannot
establish plugin state fidelity.

## Smallest next graph qualification

After the first Windows baseline is understood, the narrow next case is one
reviewed instrument feeding one reviewed effect in series. The existing
single-plugin contract should not silently stand in for a two-plugin receipt.
Each node needs its own exact extracted path, complete payload, processor and
controller identity, parameter inventory, native callback count and frame sum.
Both nodes' native state and routing must survive a separate fresh process.

For Element the existing `GraphManager` seam can add a second plugin node,
connect native MIDI input to the instrument, connect the instrument's two audio
outputs to the effect's two inputs, and connect the effect to native output.
The fixture would contain the four native I/O nodes plus two plugin nodes. The
same `.els` serializer should save the graph; the runner must compare every
node, connection and plugin observation after restore. This is an extension
plan, not a delivered or qualified chain.

The first chain should include missing-second-plugin, wrong-second-CID,
disabled/bypassed-effect and broken-route controls. Case-specific metrics must
be justified for the chosen plugins. A dry/wet comparison can demonstrate the
effect's contribution when appropriate; experimental plugins must not receive
an arbitrary universal expectation. Parallel graphs, sidechains and multi-voice
stress should follow separately once this serial case is reliable.

The current adapters remain single-plugin qualifications. Stock-application
opening, custom plugin editors absent from the frozen collection, stopped speech
text editing, wider catalogue coverage, physical listening and promotion remain
separate work. Neither a successful refusal diagnostic nor an optional host
parameter inspector supplies those witnesses.
