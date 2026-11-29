# VST-TTS-FOUNDRY-003 — POLYPHONEME and SEMANTIC VOICES

**Draft/HOLD.** Issues #823 and #824. Exact source predecessor #826:
`d5bd6a130bb07ab5347f1ca54442b9949fb03b33`. This subtree is separate from
the first-wave delivery stack #828/#830, frozen #819 catalogue, and
independent hosts #832. No first-wave state, class identity, package, or
workflow is changed.

## Workshop successor

[PHONETIC COMPOSITION WORKSHOP — 004](WORKSHOP-004.md), [M2 graphical authoring](WORKSHOP-M2.md), and [M3 performance/session delivery](WORKSHOP-M3.md) describe the stacked
workshop extension, its editable scores, GUI actions and actual SDK preset
qualification contract. Review F3-R01–R06 corrective source and tests are
carried from #836; consult the exact workshop campaign before claiming PASS.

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

## VST3 delivery and qualification

Two separate experimental x64 VST3 bundles, MHACPolyphoneme and
MHACSemanticVoices, with stable factory CIDs and four parameters each
(2300–2303 and 2400–2403). Command-based VSTGUI phrase timeline and contextual
ledger, Apply/Audition/Cancel, pagination, native PP01/SV01 within FV01 state,
mono/stereo and 32/64-bit processing, bounded sample-offset note/automation
handling, tempo scaling and block-boundary transport restart. Transport is
restart-on-seek, not absolute musical-position reconstruction.

Install the appropriate platform's two intact .vst3 directories in the
host's VST3 search path, rescan and audition separately. Windows x64 requires
the Microsoft Visual C++ 2015–2022 x64 runtime and normal Windows graphics
libraries. Linux x64 requires the runner-compatible C/C++ runtime plus XCB
(including xcb-util, xcb-cursor, xcb-xkb), xkbcommon and xkbcommon-x11,
GLib, Cairo, Pango, Fontconfig and Expat. The packages are not self-contained
Linux distributions; verify dependencies with ldd on the target system.

Build modules with the pinned VST3 SDK 3.8.0 build 66, including recursive
submodules, and configure the native project above with
`-DMHAC_BUILD_VST3=ON -DMHAC_VST3_SDK=<absolute-sdk-path>`.
Build validator, mhac_tts003_sdk_probe, mhac_tts003_editor_probe and both
modules, run native tests, record literal git HEAD in build/source-head.txt,
then run `python tools/experimental/tts-foundry/vst-tts-foundry-003/qualify_package.py <build> <sdk>`.

The original #833 package at 6b138975 passed native Windows/Linux/sanitizer,
actual SDK validator/host and clean extracted replay on Windows/Linux.
Windows HWND interaction and stopped-save were exercised; Linux editor
construction was headless only. Consult the exact candidate's CI and artifact
receipts rather than transferring a predecessor PASS to new code.
Specimens/ contains original native stereo float WAVs. ModuleSpecimens/
contains left-channel PCM16 audition copies from actual SDK-host-loaded
modules (not raw stereo or human perceptual evidence).

## Remaining limits

Steals and same-role replacement may click; role patch excitation is not
mapped to SEMANTIC VOICES (Style determines realization). No anti-aliasing
proof for spectral amplitude modulation. Authored milliseconds are not a
beat grid. Recycled host note IDs with otherwise identical identity cannot
distinguish stale releases. MIDI all-notes-off/all-sound-off host mapping,
independent Element/Bespoke hosting, comparative corpus, attached Linux
editor and owner DAW/listening remain separate gates. Native profiling is not
a physical hard-real-time guarantee. The command editor is not yet a full
direct-manipulation sequencer. Unknown/revision policies are authored,
not factual-world inference. Do not close #823/#824 or promote either instrument.

