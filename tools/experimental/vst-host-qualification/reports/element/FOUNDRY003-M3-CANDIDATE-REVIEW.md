# Foundry003 M3 additive Element fixture review

**Source review only; no new package admission or native host qualification is claimed.** This review considers exact #837 source `b0ad3689c256aea4c210af00354d8dcb99e5263d`, tree `c36672b5024257dcb2af4ca4f68f929243bfed0e`. The existing four frozen-catalogue cases remain unchanged. The package is a Draft/HOLD owner-evaluation candidate; #831 admission for an infrastructure witness does not promote its catalogue or close its owner gates.

## Recommended bounded candidate

Use **POLYPHONEME's built-in default score**, with no standard-preset import and no authored UI edits. [PolyTraits::defaults](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/plugin_state.hpp) selects `poly_preset(0)`. Its eight authored lanes use one-shot phrases; lane zero is “signal calls”, delay zero, pan -0.85, character 0.7, pitch -3 semitones, gain 0.75 and harmonic excitation. MIDI channel 1 with normalized lane parameter zero selects that lane. [Source defaults](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/authoring.hpp) and [actual processor note dispatch](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp) support a short ordinary-MIDI stimulus without transport playback or preset setup.

SEMANTIC VOICES also has a playable default scenario, but its seven authored events extend from 0 to 5300 ms and its note-on restarts the whole dialogue. POLYPHONEME gives the narrower two-second first witness. This choice makes no intelligibility, semantic or listening claim.

## Exact identity and parameters

The [factory/controller source](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp) declares:

| Field | POLYPHONEME | SEMANTIC VOICES |
|---|---|---|
| Processor CID | 83E0A7C1F9B54D62A149EC7D40A3D8B6 | C69FD17698464E02B871A2C35169DF04 |
| Controller CID | 2D6BE914715C48AD91FEA2B7C08356E2 | 5A9C7E13A12D4F09B4C38D1E76F25AA9 |
| Factory name | MHAC POLYPHONEME | MHAC SEMANTIC VOICES |
| Type | Instrument/Synth | Instrument/Synth |
| Ordered parameter IDs | 2300, 2301, 2302, 2303 | 2400, 2401, 2402, 2403 |
| Ordered names | Master gain; MIDI channel 1 lane; Tempo sync; Transport restart | Master gain; Pitch shift +0..24 st; Tempo sync; Transport restart |
| Normalized defaults | 0.8, 0, 0, 0 | 0.8, 0, 0, 0 |

All four parameters are automatable. POLYPHONEME's lane selector has seven steps, the two switches have one step, and gain is continuous. Both plugins require no audio input, accept mono/stereo output and 32/64-bit sample processing; this proposed case uses stereo float processing. POLYPHONEME reports zero latency and a 20 ms release tail. Its note-on ownership is based on native VST event identity, with anonymous same-pitch FIFO release; the existing Element MIDI adapter does not claim direct control over VST note IDs. [Engine ownership/release](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/foundry.hpp) and [SDK actual-module assertions](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/sdk_probe.cpp) are consistent with the proposed overlap/release stimulus.

## Fixture recipe, pending authenticated payload intake

The following is a **recipe fragment**, not an admissible manifest. PLATFORM, exact bundle/module paths, artifact identity, archive digests, complete payload file hashes, disposition/hold rationale and negative-control declarations must be supplied only from authenticated intake. No payload hash or initial waveform baseline is invented.

```json
{
  "schema_version": 1,
  "case_id": "polyphoneme-PLATFORM-default-score-48k-256-active-state",
  "source": {
    "repository": "techrote/MachineHumanAudioCybersemiotics",
    "sha": "b0ad3689c256aea4c210af00354d8dcb99e5263d",
    "tree": "c36672b5024257dcb2af4ca4f68f929243bfed0e"
  },
  "plugin": {
    "name": "MHAC POLYPHONEME",
    "type": "instrument",
    "class_id": "83E0A7C1F9B54D62A149EC7D40A3D8B6",
    "controller_id": "2D6BE914715C48AD91FEA2B7C08356E2",
    "parameters": [
      {
        "id": "2300",
        "name": "Master gain"
      },
      {
        "id": "2301",
        "name": "MIDI channel 1 lane"
      },
      {
        "id": "2302",
        "name": "Tempo sync"
      },
      {
        "id": "2303",
        "name": "Transport restart"
      }
    ]
  },
  "channels": {
    "input": 0,
    "output": 2
  },
  "sample_rate": 48000,
  "block_size": 256,
  "frame_count": 96000,
  "parameters": [
    {
      "id": "2300",
      "value": 0.6
    },
    {
      "id": "2301",
      "value": 0
    },
    {
      "id": "2302",
      "value": 0
    },
    {
      "id": "2303",
      "value": 0
    }
  ],
  "input_signal": {
    "type": "silence",
    "amplitude": 0,
    "frequency": 220,
    "seed": 831
  },
  "stimuli": [
    {
      "type": "note_on",
      "frame": 512,
      "channel": 1,
      "note": 60,
      "velocity": 0.75
    },
    {
      "type": "note_on",
      "frame": 8192,
      "channel": 1,
      "note": 64,
      "velocity": 0.5
    },
    {
      "type": "note_on",
      "frame": 12288,
      "channel": 1,
      "note": 67,
      "velocity": 0.5
    },
    {
      "type": "parameter",
      "frame": 24576,
      "id": "2300",
      "value": 0.4
    },
    {
      "type": "note_off",
      "frame": 32000,
      "channel": 1,
      "note": 60,
      "velocity": 0
    },
    {
      "type": "note_off",
      "frame": 40000,
      "channel": 1,
      "note": 64,
      "velocity": 0
    },
    {
      "type": "note_off",
      "frame": 48000,
      "channel": 1,
      "note": 67,
      "velocity": 0
    }
  ],
  "state_setup": "one_silent_processing_block",
  "state_setup_rationale": "The exact source publishes processor parameter snapshots at process completion. One explicitly observed silent/no-MIDI block adopts the default authored score and configured gain before native save. Fresh restoration must recover parameters before any processing, then execute the same declared silent block. Runtime voices/cursors are intentionally not serialized.",
  "exercise_editor": true,
  "required_checks": [
    "discovery",
    "identity",
    "processing",
    "parameters",
    "state",
    "topology"
  ],
  "optional_checks": [
    "editor"
  ],
  "processing_witness": "native-instance-callback-count",
  "expected": {
    "rms_min": 0.000001,
    "peak_max": 1,
    "parameter_tolerance": 0.000001,
    "audio_abs_tolerance": 0.00001
  }
}
```

Use the existing missing-module, wrong-class, malformed-native-state and no-signal controls. The initial gain is changed from 0.8 to 0.6; block-aligned automation later changes it to 0.4 while notes are active. This requires actual parameter observation and native processing, but does not by itself prove a gain-law transfer function or every note-ownership edge case. The RMS floor is a case-specific nonzero sanity requirement, not a measured baseline; the first actual waveform and refusal results remain decisive.

The explicit setup must retain the existing before-callback inventory, 0→1 native callback count, 256-frame separate finite silent WAV, zero observed input/MIDI/automation and exact stage ordering. Primary rendering must still prove 375 actual callbacks and 96000 frames; save/restore audio comparison is within one platform, with the declared tolerance. Cross-platform byte equality is not required.

[Processor state source](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/vst3.cpp) publishes its coherent parameter snapshot on completed process/flush, while `getState` reads that snapshot. Therefore a nondefault scalar change followed by an immediate stopped native save must not be assumed to persist. The declared active-save path is source-supported: the silent block adopts the prepared default score and configured gain, native save serializes FV01, and fresh restore must recover the controller parameters before any callback or reapplication. [FV01 encoding](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/plugin_state.hpp) contains authored PP01/SV01 and parameters; runtime voices, filter state and cursors are deliberately not saved. This is default-score/parameter reconstruction, not authored-editor fidelity or seamless DSP continuation.

## Existing adapter compatibility and remaining boundaries

The frozen Element adapter already supports the required exact class/controller identity, complete ordered parameter inventory, zero-input/stereo native graph, sample-offset MIDI, block-boundary normalized automation, native session restoration and explicit active-state setup. No processing or state adapter extension was identified for this recipe.

Both new plugins expose a real VSTGUI editor. The existing Element editor mode requests a custom view, opens its JUCE wrapper, shows/focuses/repaints and closes it, but has no plugin-owned authoring-control recipe; it reports control interaction BLOCKED. A JUCE component screenshot can omit native child-window pixels. The proposed first case requests `exercise_editor:true` with the existing optional editor check, so it attempts real custom-editor lifecycle after the core state/audio observations. Any unavailable lifecycle remains BLOCKED/SKIP, and authored control interaction remains explicitly BLOCKED without a recipe. No verified screenshot contents, custom-control editing, authored-history, selected-lane audition or standard-preset adoption is claimed.

Independent source review found an additional native-attachment observation gap: [pinned JUCE8 VST3PluginWindow](https://github.com/juce-framework/JUCE/blob/7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2/modules/juce_audio_processors/format_types/juce_VST3PluginFormat.cpp) stores `IPlugView::attached` success in private `attachedCalled` but can leave a visible wrapper after failure. The existing Element check only observes `isShowing()`; that is insufficient to claim native custom attachment. This affects the newly proposed custom-editor path, not the prior generic-editor witnesses. Root authorized the narrow reporting correction documented in [CUSTOM-EDITOR-ATTACHMENT-REVIEW.md](CUSTOM-EDITOR-ATTACHMENT-REVIEW.md): candidate adapter blob `9c6db50538467cba98e6966226bc625db697161a` preserves the advertised custom-editor wrapper attempt and records native attachment BLOCKED. This changes reporting only; no native attachment hook or engine behavior is added. Compilation and actual successor-campaign execution remain pending.

Linux bundles require graphical runtime dependencies for loading and the requested custom-editor lifecycle. The [upstream runtime guidance](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-003/README.md) names XCB (including cursor, util and xkb), xkbcommon/xkbcommon-x11, GLib, Cairo, Pango, Fontconfig and Expat. The artifact's actual ELF dependency intake must determine the needed runner packages; source text alone does not attest loader closure. Existing Xvfb application startup remains required. No physical device or owner audition is inferred.

The separate package audit below completed after this source recipe was prepared. Root authorized only additive infrastructure-witness admission; actual hosting results remain pending.

## Authenticated intake and signal expectation

Data-only intake [run 46296768376](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46296768376), job 141452413925, executed at `ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f` and verified all 91 Linux and all 95 Windows manifest files, exact source/tree and complete outer/inner digests. Its durable derived receipt blob is `cba6c95ba72c7cb0cee9b887aec1104463d05fab`. This authenticated bytes without executing a module and did not award hosting, catalogue or owner-acceptance credit.

The resulting reviewed manifests are [Linux](../../fixtures/instruments/polyphoneme-default-score-linux-active-state.json) (Git blob `d1ae3da1d1b44b546e29015e2022773ce0581bed`) and [Windows](../../fixtures/instruments/polyphoneme-default-score-windows-active-state.json) (Git blob `a3288aa754073ac4575d535ba0683bf8688c99ae`). They bind complete bundle payload maps containing five Linux files and seven Windows files. Actual Poly module hashes are Linux `51b52c90f701e3e050600b1b47173adc0f355d6fb3c4297812fdfad4ab155033` and Windows `6497ce6d4c433310f64566816ce3fd36712409c18540fe78b9e08b3fd4afd447`. Both explicitly remain infrastructure-witness-only under Draft/HOLD. No original fixture changed.

The peak ceiling 1 is supported by this specific engine, not a universal MHAC limit. The [pinned phone coefficients](https://github.com/techrote/MachineHumanAudioCybersemiotics/blob/b0ad3689c256aea4c210af00354d8dcb99e5263d/tools/experimental/tts-foundry/vst-tts-foundry-001/phonetics.hpp) keep voiced/noise values within 0..1. Harmonic normalization bounds its sum by 1; lane 0 harmonic mode scales noise by0.15, giving an excitation magnitude bound 1.09. Each initially-zero complex resonator applies a rotation with magnitude r < 1 plus (1 - r) times excitation, so its magnitude remains within that input bound; the resonator weights and dry/resonance mixes are convex. Unit gain, attack, end envelope and release do not exceed 1. With this case's lane gain 0.75, master gain at most 0.6, three note velocities summing 1.75 and the engine's capacity divisor 8, the ideal per-channel bound is approximately 0.107296875. The ceiling 1 leaves substantial floating-point margin. Even the coarser eight-voice hybrid excitation bound yields 0.72 for these gain settings.

The RMS floor remains a declared nonzero sanity check rather than a fabricated measurement. Actual finite waveform measurements, fresh-process agreement and deliberate no-signal refusal remain decisive. This recipe does not assert intelligibility, semantic understanding, perceived quality or physical listening acceptance.
