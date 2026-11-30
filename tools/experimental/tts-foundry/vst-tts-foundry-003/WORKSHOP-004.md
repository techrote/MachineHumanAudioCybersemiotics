# PHONETIC COMPOSITION WORKSHOP — M1 checkpoint

**Draft/HOLD, unqualified until exact-head checks.** Refs #823/#824; stacked on #833
at 6b13897578d1842d195540b4ae7828d85be89ce6. Accepted main at inspection:
495a98ca12bae467a507031f04931aa4254b1866. Preserve #826, #828/#830, #819,
comparative #834 and independent hosts #832. Independent review #836 subsequently became visible; its exact candidate
79dd4425cce5970a828f23d4bc539f9d901392fe completed native (46285266172),
module/extraction (46285266212) and integrity (46285266253) successfully.
This branch reconciles that exact corrective source and retained tests.
It does not mark the independent review closed or claim qualification of
the combined tree. See WORKSHOP-RECONCILIATION.md.

## M1 design

This additive slice retains PP01/SV01/FV01, parameter IDs, CIDs, DSP, processor
and mailbox contracts. No new instrument or scientific claims. The old precise
command path and old presets 0–3 remain. Both editors add native VSTGUI buttons
with receipt-driven state display. POLYPHONEME exposes eight selectable lane rows,
paged phone cards, duration/pitch/stress increments, adjacent moves, repeat and
whole-lane reverse. Phone cards display token and duration; the selected unit
inspector exposes stress and pitch. SEMANTIC VOICES exposes event-ID selection,
stable-ID retiming, role-style cycling, removal and actual compiler status/rule.
Retiming may change contextual acceptance, intentionally; it never rewrites
event identity or the authored phrase. The existing command field handles
complete lane/role/event/rule and pronunciation edits.

The graphical surface is click-based, not yet a proportional drag/resize
sequencer. No undo/redo, drag, viewport zoom, graphical event creation, role
creation beyond the existing four roles, per-lane audition, or transport change
is claimed. Existing host-relative time semantics (milliseconds at 120 BPM;
sync scales by current BPM / 120) are unchanged. Absolute-position seek and
click-free steals are separate follow-up/reconciliation gates.

## Workshop scores

| Preset | POLYPHONEME | SEMANTIC VOICES |
|---|---|---|
| 4 | Paper Canon: staggered echoes of folded light | Two Lanterns: disagreement, same-source revision, acknowledgement |
| 5 | Hinge Hocket: eight short alternating syllable entries | Unsent Atlas: unknown, missing target, interrupt |
| 6 | Tidal Ostinato: looping rate and pitch counterpoint | Glass Door: one fictional phrase through distinct role styles |
| 7 | Breath Lattice: breath excitation and overlapping loops | Tide of Clocks: rhythmic interruption and wrong-source negative witness |

Select a named preset, select a row/unit, edit and Apply (or use exact commands).
Apply + Audition and Cancel remain available above. No claim that listeners
recognize meaning, identity, or linguistic content. These are original fictional
creative scores, not the comparative laboratory corpus.

Additional command syntax:
- slice lane first count reverse|repeat|left|right
- slice lane first count duration|pitch|stress signed-delta
- slice lane first count scale factor
- retime event-id time-ms
- style role-index style-index
- preset 4..7

Lane, phone, and role indices are zero-based in commands. Slice range is
half-open, count >=1, no wrap. Invalid edits reject without changing state.
Duration range 10–4000 ms, pitch ±2400 cents, stress ±100, maximum 96 phones.

## Reproduction and boundary

Use the inherited CMake native target. Its specimens/workshop directory is
designed to contain eight original raw float WAVs, exact editable PP01/SV01
state, contextual receipt CSVs and peak/RMS index from the actual native engines.
The native test asserts transaction refusal, exact authored-state reopen,
performance tuple movement and a nonzero rendered difference after pitch edit.
No render or test is claimed until the campaign runs. These authored files
are NOT standard VST presets. The module probe additionally uses the pinned SDK
PresetFile implementation and actual loaded component to write eight standard
.vstpreset files under ModuleSpecimens/Presets. FV01 carries all persistent
state, so there is no independent controller-only chunk; the SDK restores
component state to the actual controller and checks its parameter adoption.
The probe rejects foreign CIDs, checks exact FV01 bytes after loading, and checks
an edited preset changes the actual module render. The extraction pass reloads
the packaged preset bytes rather than regenerating them. All claims remain
conditional on successful exact-head execution.

The extended Windows editor probe is designed to exercise actual named preset,
row/unit selection, duration and move buttons, event retiming, role style,
stopped-save, audition and cancel. It decodes the real saved FV01 state. Linux
remains headless construction. Drag/resize with mouse gestures is not implemented. No four-instrument host claim.
For a conditional workshop recipe use the shared motif "fold the light / a
door of glass": LOGOS melodic phonetic motif, ARTICULUM sustained vowel
resonance and tract gesture, POLYPHONEME Paper Canon, SEMANTIC VOICES Glass
Door. Start at 120 BPM; hold POLYPHONEME lanes at MIDI pitches 48,51,54,57,60,
63,66,69 on mapped channels for eight seconds; trigger SEMANTIC VOICES at
the next phrase boundary. Independently load qualified first-wave packages
only. This is a recipe, not a created or reopened Element/Bespoke session.

No local repository checkout, SDK compilation, or specialist subagents were
available in this session. Source changes are submitted for hosted exact-head
qualification. Actual successful module/preset/graphical interaction evidence and independent
review reconciliation remain mandatory. Do not merge, promote, or close population
issues.
