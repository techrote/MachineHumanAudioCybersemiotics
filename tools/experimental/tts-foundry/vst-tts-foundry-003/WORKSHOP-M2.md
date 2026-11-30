# PHONETIC COMPOSITION WORKSHOP — M2: graphical authoring

**Draft/HOLD.** Based on reconciled M1 66e34c8653572fae4629b9e96dda4084465f38f1
(tree 8fe412191095ec7105a306ea98d91ec6db137faf). M1 native 46286046707,
modules/extraction 46286046699 and integrity 46286046696 all passed.
Windows artifact 15320346190 (outer SHA256
797bcca0bc193e86cb4f1a05bda27211bbb9ce978ef8d8530df9569f7cb0cee0,
inner logged 16db6387c332b29bfdab0db4439b352ca40e88de7ab3c58bc1305b054ee54292).
Linux artifact 15320073444 (outer
1f971090561ef1ec7db9fad4a7d3d98ff23857a27c0229e6228fc02bdcc36aae,
inner logged 2f48d5fd98bfc0ff50e528e7518fcf592667b2b18c9ea3cc7c4e07d73a02b240).
Metadata/log receipts, not local byte audit. Preserve all frozen predecessors
and independent review F3-R01–R06 fixes. M2 requires new exact-head evidence.

## POLYPHONEME authoring

Select one of eight lanes or click a phone in its time-proportional graphical
row. The timeline shows the authored delay, rate-adjusted phone durations,
pitch/stress marks and loop end. It uses reference milliseconds at 120 BPM,
not current DAW position. Drag a sufficiently wide phone's right edge to
change duration; drag its body horizontally to a different phone's centre
to reorder the exact phone/performance tuple. A drag commits one transaction
at release; a cancelled gesture does not mutate state. Short phones can be
edited with the original discrete unit controls or precise command path.
Use Zoom +/-, Time -/+, Home and Snap (off, 25 ms, 125 ms; the latter is one
sixteenth note at 120 BPM). The displayed extent is one authored loop cycle,
not endlessly repeated blocks; no runtime playhead is implied.

The dedicated lane phrase form compiles supported text or an explicit
pronunciation override. Recompile intentionally replaces phonetic performance
with defaults; use existing phone controls for precise overrides. Lane patch
fields (pitch, pan, gain, character, rate, delay, loop, excitation) update
without regenerating the phone sequence or discarding edited tuples.
Excitation: 0 harmonic, 1 breath, 2 hybrid. MIDI channel mapping remains
the inherited host parameter/modulo behavior.

## SEMANTIC VOICES authoring

Each paged chronological event has a proportional start and compiled nominal
duration; unaccepted events are narrow markers, not invented utterances.
Click a card to inspect ID, source, target, compiler decision and selected rule.
Drag horizontally to retime by unique ID, retaining the original override.
Actual audible duration may differ because of interruption/replacement.
Colour/status represents compiler decisions, not inferred meaning.

Edit source, time, intent, knowledge and target independently of pronunciation.
Apply event fields preserves the exact existing phrase; Add event assigns a
fresh ID above surviving event IDs and referenced targets. It starts with rule
realization; select it and optionally Recompile override. Use rule clears only
the override. Role profiles and seven rule templates have separate forms;
Load role/rule selects the index, Apply or Recompile changes it. Four-role
and 32-event limits remain. Existing arbitrary rejected/unresolved authored
events are retained. Duplicate IDs cannot be edited by ambiguous selection.
All metadata is explicitly authored fictional content, not a model of reality.

## History and safety

Undo/redo uses sixteen bounded authored snapshots per direction, shared by
all editors of one controller. Only matching accepted processor receipts
mutate history; rejected commands and viewport changes do not. Undo/redo
publishes a fresh outer generation and restores exact prior document content;
host restore clears session history. Request correlation rejects delayed
receipts from other transactions, including a restore with reused authored
generation. Full asynchronous-host lifecycle/threading review remains open.
Processor-side DSP, real-time mailbox and snapshot contracts are otherwise
unchanged. CIDs, parameter IDs and PP01/SV01/FV01 remain stable.

## Evidence

Native tests cover coordinate inversion, rate-aware geometry, snap, bounded
move, patch/phrase separation, role/event metadata, ID preservation and
history. Windows HWND probe retains M1 checks and adds actual phone edge/body
drag, event drag, undo/redo, phrase form recompilation, event creation and
rule fallback, viewport state neutrality, stopped-save and audition/cancel.
The package gate requires WORKSHOP_M2_GUI_PASS on both built and extracted
Windows module runs. Linux remains headless editor construction. Existing
SDK preset and render-change checks remain mandatory. Actual screenshots,
Linux attachment, host async stress, independent review, per-lane audition,
absolute seeking, smooth transitions and full four-instrument session remain
separate gates. No independent subagents or physical audition in this session.

## Commands

lanephrase lane | text | optional phones
lanepatch lane pitch pan gain character rate delay-ms loop excitation
move lane from-index to-index
eventmeta id source ms intent knowledge target
eventnew source ms intent knowledge target
eventphrase id | text | optional phones
clearphrase id
rolepatch role note pitch pan gain character rate style
addrole

All command indices are zero-based, event IDs positive; field validation is
transactional. No additional instruments, automatic merge or scientific claim.
