# Campaign 009: Bespoke native MIDI initialization

## Actual evidence and disposition

Implementation `1bb01ff70aad3fd08aaebcd3379be2529982da35` ran in
[qualification campaign 46299303099](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303099).
This is an instrumented Bespoke application candidate in Draft/HOLD. These observations do not establish stock-application qualification, catalogue promotion, modified-binary redistribution permission, or physical owner audition.

The exact original artifacts are:

| Lane | Job | Artifact | Bytes | SHA-256 |
|---|---:|---:|---:|---|
| Bespoke Windows x64 | 141460596356 | 15326251710 | 673114 | cee84e05be604e24aa324da9842553c33c4127bb2471d2c35666af21f113099b |
| Bespoke Linux x86-64 | 141460596261 | 15325273492 | 140829 | d8a2999773cc23ed17baf73a05d95a14e2326e642464bc8081e6efdf93874745 |

The read-only completed-lane inspectors authenticated those original ZIP bytes and emitted their exact receipts:
[Windows inspection 46302731721](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46302731721),
job 141471079762; and
[Linux inspection 46302065650](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46302065650),
job 141468994374.
Inspection success means successful acquisition and evidence retention. It does not change the native campaign's aggregate FAIL.

The Windows source-built Mesa provider completed successfully. Actual early graphics observation was
`3.3 (Compatibility Profile) Mesa 26.2.8`, renderer `softpipe`, vendor `Mesa`.
Both loaded DLLs were observed in the Bespoke executable directory and matched the common runner's exact adjacent-library policy. The build receipts give:

| Runtime library | SHA-256 |
|---|---|
| opengl32.dll | 989bd37586f7b4305fc9b1f94f9bd6c3e94e84e0586cb43602f4ac80ffe5f262 |
| libgallium_wgl.dll | 8abf6cbfe08bd6b924c51bffb8f3323ab8e4908c07c1ecb46a082a3497a6045e |

This closes the previously observed Windows graphics prerequisite for this exact source build and runtime. It does not retroactively change the campaign 006 GL 1.1 BLOCKED result, campaign 007 linker selection failure, or campaign 008 MASM-inventory refusal. No host or Mesa binary is included in this report.

## The zero-MIDI setup failure

All four executed Bespoke cases that requested `one_silent_processing_block` failed at the first declared setup callback:

- Windows Golden Receipt active-state case.
- Windows Freeze Socket active-state case.
- Windows POLYPHONEME default-score active-state case.
- Linux POLYPHONEME default-score active-state case.

The observed native input MIDI counter changed from 0 to 17 during that one callback. Each callback completed with 256 actual processed frames; the original protocol required zero input MIDI. The adapter returned structured FAIL with exit code 2 and the diagnostic
`declared silent state setup received native MIDI input`.
No altered acceptance rule was applied. The original cases must continue to reject this sequence.

The Linux POLYPHONEME case had already discovered and instantiated the authentic extracted module and observed the expected processor/controller CIDs, all four parameter identities, and their configured values. Its separately retained setup WAV was finite and silent (RMS 0, peak 0), with SHA-256
`34c1595598f81d58a52c50a9b350f53930f899b9f1000bc0ee1406175ccc39a1`.
It did not proceed to native project save, primary rendering, fresh-process restore, or editor inspection.

## Source-supported cause and exact prospective sequence

The pinned host is
[Bespoke e5195c38fdb2a7de5372a5e6d86fc63a0e433450](https://github.com/BespokeSynth/BespokeSynth/tree/e5195c38fdb2a7de5372a5e6d86fc63a0e433450).
The following behavior is in the genuine host, outside the qualification extension:

1. [VSTPlugin.cpp](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.cpp) defines global modulation index 16 and initializes 17 channel-modulation slots.
2. [VSTPlugin.h](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.h) initializes each slot's last pressure to 0, the ordinary MIDI channel to 1, and voice-as-channel/MPE routing to false.
3. [ModulationChain.h](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/ModulationChain.h) defines default pressure as 0.5; default pitch bend and modulation wheel are 0.
4. During the first native `VSTPlugin::Process`, every slot sees the pressure change from 0 to 0.5. Non-MPE routing maps every slot to channel 1. The host inserts channel pressure with `int(0.5 * 127) == 63` at sample offset 0.
5. Pinned [JUCE 7 MidiMessage.cpp](https://github.com/juce-framework/JUCE/blob/4f43011b96eb0636104cb3e433894cda98243626/modules/juce_audio_basics/midi/juce_MidiMessage.cpp) encodes channel-1 channel pressure as the two bytes `[208, 63]`.

Two specialists independently checked this source chain. It predicts **17 ordered messages, each `{sample_offset: 0, bytes: [208, 63]}`**, for the controlled initial patch. Campaign 009 observed the count only. The exact bytes and offsets remain a source prediction until the new bounded observer executes.

This behavior is native host initialization, not fixture note injection. It must not be removed by clearing the MIDI buffer, changing the native pressure default/last-value fields, or inserting an undeclared processing callback.

## Additive protocol and observation requirements

A separately named prospective mode,
`one_silent_processing_block_with_native_initial_midi`,
declares the exact per-host setup sequence in `state_setup_midi_by_host`.
The Element expectation is an explicit empty array; the Bespoke expectation is the 17 ordered two-byte messages above. The existing zero-MIDI mode and its cases are unchanged.

The Bespoke extension copies the actual input buffer metadata immediately before the real native plugin's `processBlock`. Its fixed observation window holds at most 256 messages and 16 bytes per message. It records a separate total count and overflow flag; an incomplete capture or mismatch with completed-callback input counts fails. Resetting this observation window does not reset plugin counters, alter state, or alter the MIDI buffer.

The setup report must expose the observed ordered bytes, offsets, total count, and overflow=false. It must still demonstrate zero preceding callbacks, restored parameter verification before any callback, exactly one declared native setup callback, silent audio input, and zero fixture MIDI/parameter events. Only an exact observed match can satisfy the new mode.

Primary processing additionally records actual native MIDI totals and bounded messages. Each primary message's `frame` is the native processed-frame count relative to the primary-window start plus its actual block sample offset. This distinguishes observed plugin inputs from fixture dispatch counts. The primary audio requirement remains 375 completed callbacks and 96000 processed frames.

These source changes require subsequent native CI compilation and execution. This finding report does not grant them qualification credit.

## Original stopped-save cases and the limits of campaign 009

The common Windows runner reports PASS for original stopped-save Golden Receipt and Freeze Socket, including separate save/restore processes, exact restored parameters, bit-identical primary sample arrays (reported maximum delta 0), native generic-editor control mutation/restoration, and all four intended negative refusals per case.

Bespoke's native `VSTPlugin::ApplyPendingState` restores saved parameter-slider values after component state. Consequently, its stopped-state outcome can legitimately differ from Element's outcome. The independent archive audit must decode native slider restoration and embedded component values separately.

Two native projects are retained in the authenticated Windows artifact:

| Member | Bytes | SHA-256 |
|---|---:|---|
| campaign/golden-receipt-windows-48k-256/audition.bsk | 2582 | 527abebf9a00a2d489dd300f6ec7ea56ad4add0139afb129ad1cbb496645c587 |
| campaign/freeze-socket-windows-48k-256/audition.bsk | 2816 | 6dce2ef13c1b933e0ab9d47d3bdd93bff369371bb2503c6ed215e67aba33f720 |

The corrected archive-only audit subsequently passed in
[inspection 46304884426](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46304884426),
job 141477847425, infrastructure `6254fa18b0e4fa4cb75c388a4e55646cf2bd0353`.
It independently parsed 63 members and tracked 15 distinct native invocations.
Both original stopped cases are complete within their declared scope, with exact
fresh-process sample equality and all eight intended negative refusals.
It decoded default-valued embedded processor snapshots separately from the
configured native FloatSlider values actually restored by Bespoke.
The three original Windows active-state refusals remain consistent adverse
evidence; the complete native campaign remains FAIL.
The first audit's legacy-type assumption was retained as reader failure evidence,
then corrected to require the observed, source-defined canonical `plugin` type.
No native project bytes or application results changed.

Campaign 009's primary report records actual process-call and frame totals, plus the six scheduled fixture note dispatches for the instrument. It does **not** record the complete primary plugin-input MIDI count or bytes. The six dispatches must not be described as the complete plugin input stream. The source-bound qualification mode saves the stopped project before its deterministic Render call and does not start physical audio callbacks; the old report also lacks a separately observed pre-save counter. Those are explicit limits of the historical evidence, addressed prospectively by additional observation rather than retrospective inference.
