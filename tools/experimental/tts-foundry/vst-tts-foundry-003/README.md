# VST-TTS-FOUNDRY-003 — native experimental checkpoint

**Draft/HOLD.** Issues #823 and #824. Exact source predecessor #826:
`d5bd6a130bb07ab5347f1ca54442b9949fb03b33`. This subtree is separate from
the first-wave delivery stack #828/#830, frozen #819 catalogue, and
independent hosts #832. No first-wave state, class identity, package, or
workflow is changed.

## Workshop successor

[PHONETIC COMPOSITION WORKSHOP — 004](WORKSHOP-004.md) describes the stacked
workshop extension. The M0 descriptions and limitations below are historical;
see #833 and the workshop exact-head qualification for current evidence.

## Implemented substrate

- **POLYPHONEME:** eight runtime voice slots with independent phone cursor,
  per-lane phrase, edited durations/stress/pitch, delayed starts, loop/one-shot,
  character, rate, pan, excitation modes, and deterministic release-first then
  oldest stealing. Explicit MIDI identities use channel + ID; anonymous notes
  use channel/pitch FIFO release. Voice note-on/off and tick operate on fixed
  arrays; phase and filter states are owned by each voice. Formant resonator
  coefficients are compiled outside the audio path. The synthesis architecture
  uses bounded harmonic/noise excitation and complex resonators, distinct from
  LOGOS's additive harmonic Gaussian envelope.
- **SEMANTIC VOICES:** four fictional voice roles, up to 32 ordered authored
  events, explicit statement/unknown/uncertain, revision, acknowledgement,
  disagreement and interruption relations, editable rule phrase documents and
  per-event lexical/phonetic override. Receipts retain event ID, target,
  explicit decision and rule selection. Revisions require original source;
  unresolved target is not converted into an assertion. Revision/interruption
  supersede future target output, not past receipts. Same-role replacement is
  explicit; overlapping separate roles are permitted. Spectral-carrier
  amplitude modulation is a distinct synthesis path, with six acoustic styles.
- `PP01` and `SV01` authored-state formats, explicit little-endian fields,
  inherited PH02 phrase documents, bounded decoding and exact re-encoding.
  Runtime cursors and DSP state are deliberately not serialized. The event
  ledger includes rejected and unresolved authored events.
- Native test and specimen generation on Linux/Windows, ASan/UBSan on Linux.
  Raw stereo 48 kHz IEEE float WAVs, original authored-state bytes, contextual
  receipt CSVs, peak/RMS CSV and 1/2/4/8-voice 32/64/256-block timing CSV.
  CI measures wall-clock block duration on hosted runners, not hard RT or
  physical device performance. No listening or intelligibility claims.

## Run locally

```sh
cmake -S tools/experimental/tts-foundry/vst-tts-foundry-003 -B tts003 -DCMAKE_BUILD_TYPE=Release
cmake --build tts003 --config Release --parallel 2
ctest --test-dir tts003 -C Release --output-on-failure
```

Linux sanitizers: configure a separate build with
`-DMHAC_SANITIZERS=ON -DCMAKE_BUILD_TYPE=RelWithDebInfo`. Native outputs
are in the selected build's `specimens/` directory. The fixtures are
synthetic artistic works: not evidence of intelligibility, language
understanding, perceived identity, affect, or communication efficacy.
The inherited English-like grapheme-to-phone heuristic is not a language
model; unsupported text/truncation are refused during score compilation.

## Qualification and implementation gaps

This is **native M0 only**, not a VST3 package or completed instrument.
No processor/controller class IDs are allocated yet; no DAW editor, controller
transport, state bridge, tempo/transport, stems, independent module/validator
or application-host evidence exists for these new instruments. `adopt_stopped`
requires external stopped lifecycle ownership; it is intentionally not a
concurrent live-control API. Current steals and same-role replacements are
abrupt, so clicks are possible. Role patch excitation is not yet mapped to
SEMANTIC VOICES (its separate Style controls determine the realization).
There is no anti-aliasing proof for spectral amplitude modulation. Timing
uses absolute milliseconds, not DAW beats. Unknown/revision policies are
explicitly authored templates, not a factual-world model. Per-phone
performance and role controls are currently authored through C++ fixtures,
not an end-user editor. No measured automation-density or comparative
17-item corpus results yet. Existing first-wave packaging failures remain
separate.

Next gates:
1. Review native qualification and improve click-free bounded transitions,
   voice-level control, tempo grid and authored transformations.
2. Establish noncolliding processor/controller CIDs and param IDs against live
   catalogue and active stacks. Separate VST3 state transfer and generation
   adoption, with stopped-host save witness; never compile on audio thread.
3. Actual graphical stacked timeline and context/rule editor, sample-accurate
   MIDI/automation, transport, state, preset and lifecycle tests.
4. Pin exact SDK 3.8.0 build 66 using inherited SDK lock/verification, build
   actual modules; validate, extract, repeat and prove all inner resources and
   actual factory identities. No catalogue promotion.
5. Run 17-item comparative laboratory corpus and application-host qualification
   where eligible; independent review and owner audition before any promotion.

Do not close #823 or #824 or mark this PR ready on the basis of M0.
