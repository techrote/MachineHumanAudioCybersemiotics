# Opt-in Element input MIDI candidate (Draft/HOLD)

Refs #831 #832 #848. Existing witness branch only. The earlier exact M5 core evidence is immutable.

- Set MHAC_ELEMENT_MIDI_TRACE=1 only in the hardware-free instrumented adapter process for diagnostic runs. No stock app, real-time or physical acceptance. The default is off.
- The generated graphbuilder override observes actual ordered MIDI metadata immediately before the real non-bypassed instance call, filters the selected processor, and retains the existing completed callback/frame/MIDI counters afterward. Separate trace windows per setup and primary render; fixed 256 events / 16 bytes; overflow, invalid coordinate, ordering or count mismatch fails the opt-in phase. No expected sequence is echoed as actual input.
- The new candidate is source-only pending full native build and run; no native qualification credit. Bespoke fixture correction has not been applied.

## New actual archived observations

Python read-only audit of 3 actual downloaded ZIPs, SHA-256 checked against the #831 recorded digests, CRC and unique members checked, each successful save/restore adapter report matched its case invocation ID and native callback/frame count (375/96000). Bespoke Windows 15518927826 (248 members) and Linux 15513386720 (251): 16 phases, 272 setup messages match the declared initial MIDI, 96 primary messages; each phase has six complete ordered MIDI observations, 5 exact frame matches and final note-off [128,67,0] at 47999 (offset 127), rather than declared 48000. Capture totals, captured counts and counter deltas agree, no overflow. Element Windows 15518891254 (146): 8 phases with six observed primary messages by count but no actual byte/offset list. These are archived observations, not new host executions.

Next: compile and run opt-in Element diagnostic on exact M5 artefacts, compare actual ordered trace with the unchanged Bespoke evidence; then run paired Bespoke original/corrected timestamp variant with full native traces and WAV comparison. Preserve current stopped-save and custom-editor holds. No workflow request or native run in this commit.
