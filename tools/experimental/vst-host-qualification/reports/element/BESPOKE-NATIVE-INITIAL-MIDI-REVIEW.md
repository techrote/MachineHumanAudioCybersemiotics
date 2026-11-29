# Independent review: Bespoke native initial MIDI and additive state scenario

**Draft/HOLD. Source review of prospective changes; no new runtime success is inferred.**

## Actual adverse evidence

The original campaign009 Bespoke Windows artifact **15326251710**, 673,114 bytes, SHA-256 **cee84e05be604e24aa324da9842553c33c4127bb2471d2c35666af21f113099b**, was authenticated by read-only [run 46302731721 / job 141471079762](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46302731721/job/141471079762). It belongs to native implementation **1bb01ff70aad3fd08aaebcd3379be2529982da35**.

The original POLYPHONEME one_silent_processing_block case reported initial gain 0.6000000238418579 and other parameters zero before any callback. Its one 256-frame native callback produced finite zero audio but observed **17 MIDI input events**, then correctly failed with "declared silent state setup received native MIDI input". Native session save and restore did not occur. That report counted events; it did not capture their bytes. The original strict-zero case remains unchanged.

## Independent primary-source reconstruction

Pinned Bespoke source is **e5195c38fdb2a7de5372a5e6d86fc63a0e433450**.

- [VSTPlugin.cpp](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.cpp), blob **160326115af4c6704952dba252baac444391633d**, defines global-modulation index 16 and creates index + 1 entries, hence 17. Its actual Process loop visits every entry and queues changed pressure at sample offset 0.
- [VSTPlugin.h](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.h), blob **bc209c97ac0934a9dc57a543b657d09858451e12**, initializes last pressure to 0, MIDI channel to 1, and voice-as-channel routing to false. LoadLayout also defaults that routing option to false.
- [ModulationChain.h](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/ModulationChain.h), blob **98d276bc9c5bd3f953d9f39d260893e30e94c31b**, initializes modulation pointers to null and default pressure to 0.5f; default pitch bend and mod-wheel are 0.
- Pinned [JUCE7 MidiMessage.cpp](https://github.com/juce-framework/JUCE/blob/4f43011b96eb0636104cb3e433894cda98243626/modules/juce_audio_basics/midi/juce_MidiMessage.cpp), blob **2550db26d86ab31ada6c7a03bdde2e66b8ddfb78**, encodes channelPressureChange with a D0 status byte on channel 1 and an integer pressure masked to seven bits.

Under this exact default routing, every slot sees pressure change 0→0.5. The native expression 0.5×127 becomes 63.5 and converts to integer 63 for channelPressureChange. This predicts **17 ordered messages, each sample_offset 0 and bytes [208, 63]**. This is an independently source-derived prediction, not a retroactive byte observation from campaign009.

## Prospective observer review

Reviewed source candidates:

| File | Git blob |
|---|---|
| adapters/bespoke/MHACQualification.cpp | 32b7118b1a1d7390e35e670d2da02fcdf2385b96 |
| adapters/bespoke/upstream.patch | d3bc5d79c7967a4bcc6f75c01160db7f84c3702b |
| adapters/element/main.cpp, additive mode plus failure checkpoint | 57c6a91e93e2551d7d94e6c1b0a492dfe633e400 |

The Bespoke patch copies the actual native input buffer immediately before processBlock into a fixed 256-event, 16-byte-per-event observation array. [Pinned JUCE7 MidiBuffer.h](https://github.com/juce-framework/JUCE/blob/4f43011b96eb0636104cb3e433894cda98243626/modules/juce_audio_basics/midi/juce_MidiBuffer.h), blob **404ccf17c663ad379ef7755d1c80fd4eee7d4857**, explicitly supports read-only range iteration and the data/numBytes/samplePosition metadata fields used. The observer does not edit the buffer or call the plugin.

The final patch also restores canonical Git diff index lines and three context hunks. An independent bounded in-memory application against the exact pinned VSTPlugin.cpp/.h originals produced the same normalized source bytes as the earlier reviewed patch and matched exact generated blobs **900701821a58c717515a07ab38a57f8272080409** and **e04b6948783b49203c9e1348f823a4778130e7a2**. The other seven patch sections were byte-identical. The actual checkout/diff gate remains the execution authority.

Lifetime callback/frame/MIDI counters advance after the actual processBlock returns. The observation-window reset only changes capture bookkeeping and its frame origin; it does not reset those lifetime counters, plugin state, native modulation fields or queued MIDI. The instrumented hardware-free callbacks run on the message thread while the pipeline is quiescent between operations, matching the non-atomic capture-storage lifetime. JSON allocation occurs afterward, outside the native callback.

Observed overflow, invalid offsets, truncated byte capacity or disagreement between captured events and completed-callback counts causes failure after retaining the available receipt. First-callback parameter observations remain before any processing. The original zero-MIDI mode still rejects the original 17 events.

The separately named mode one_silent_processing_block_with_native_initial_midi requires a declared per-host sequence. Bespoke compares observed offsets and bytes to that sequence. Element requires an explicit empty expectation, preserves its native zero-count assertion, and emits an empty observed list only after the real count proves that the input buffer was empty. It does not copy a request into an observation.

The Element pre-editor failure checkpoint was independently reviewed by specialist B: incomplete status remains FAIL and CORE_COMPLETE_EDITOR_PENDING, with an explicit error. Only normal editor handling plus graph cleanup clears the error and writes COMPLETE/PASS. This preserves evidence after fatal native GUI exits without granting incomplete-phase success.

## Scope and pending proof

No concrete native metadata API, observer allocation, state-ordering or count-reset defect was found in this source review. The fixed bounds intentionally limit the first qualification slice; an overflow cannot be accepted silently. Actual native compilation, exact observed bytes, main rendering and fresh-process audio/state equality still require the next campaign.

This additive scenario does not weaken historical failures, suppress native messages, prime the processor through undeclared callbacks, reapply restore parameters or modify the distributed MHAC binaries. It qualifies only its explicitly declared host initialization behavior. It does not establish general MIDI transparency, full note ownership, authored-score editing, stock-application qualification or physical owner audition.
