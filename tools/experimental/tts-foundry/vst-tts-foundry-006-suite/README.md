# MHAC — Foundry 006 source convergence and owner delivery

**Draft/HOLD.** No merge, catalogue promotion, identity/state changes or new instrument. Distribution authority remains the qualified #843 M5 collection, not incidental rebuilds from this source branch. #832/#842 own independent host remedies; #607 owns eventual catalogue integration.

## Source reconciliation

This is a two-parent, path-controlled source admission: first parent #843 `778439ddcfbf705eace8576f409e25dadacf6c41` (includes #838 distribution fixes and #839/#843 collection), second parent #837 `ef799646a9a53ec5c21666ade116d15bc8259fd2` (qualified M5 plus composition evidence). Preserve exact first-wave subtree `1227465e2a609e894d30d22270a6d0f358366898` and import exact second-wave subtree `83a819dfc8ca2d327e703891f92868f62ac21fd8` and composition subtree `e93de679588cadb3c1e6da4a59e7169a47fa7f0c`. Comparison of first-wave trees shows differences confined to CMake resource fixes, guide, SDK probe, package validator and additive delivery tools; all existing first-wave synthesis/state/phonetics headers match the M5 predecessor, including phrase_authoring.hpp. Preserve first parent's first-wave files and collection. Do not import the three original #837 workflow files into this successor: their frozen campaigns and source remain recoverable on #837; this new unified workflow runs the inherited two-wave native, sanitizer, module, resource, editor, preset and extraction contracts from one checkout. Existing first-wave workflow remains untouched; no repeated #843 artifact reassembly. Source builds are explicitly separate from the frozen byte-qualified distribution.

One command orchestrates both existing CMake projects with a shared verified SDK checkout and separate build directories (prevents duplicate target/resource ownership). SDK compilation caches remain separate; no risky CMake refactor or unqualified DSP edits. For developers, run from a clean repository checkout:

```sh
python tools/experimental/tts-foundry/vst-tts-foundry-006-suite/suite.py verify
python tools/experimental/tts-foundry/vst-tts-foundry-006-suite/suite.py native --build /path/to/new/native-build
python tools/experimental/tts-foundry/vst-tts-foundry-006-suite/suite.py vst3 --build /path/to/new/vst-build --sdk /path/to/pinned/vst3sdk
```

The SDK root and recursive pins are verified via original verify_sdk.py. Linux sanitizer option: `sanitizer --build /path/to/new/sanitizer-build`. Windows use 64-bit Visual Studio CMake tools. Existing platform dependency installation and clean Linux first-wave gate are retained in CI. A fresh build's package receipts identify its actual new source SHA/tree. Do not represent historical distribution hashes as hashes of fresh builds.

## Owner installation and first session

Use the final [Windows M5 archive](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346821/artifacts/15369197038) or [Linux M5 archive](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346821/artifacts/15367853489). Do not use PARTIAL assembly archives. Extract the outer ZIP, retain its receipts, then extract the inner MHAC-TTS-FOUR-M5 archive. Do not mix versions with earlier installed identical CIDs. Close the host, back up any old MHAC bundles, then copy the four intact .vst3 directories to the host's supported VST3 location (Windows standard system path C:\Program Files\Common Files\VST3; Linux typically ~/.vst3 or host configured directory). Do not copy individual DLL/SO files alone. Install the documented runtime dependencies; do not bundle system libraries. Scan in the host. Start with master monitoring low. Import the named standard preset through the host (not raw PP01/SV01/FV01/LG02/AR03 files). Keep the composition and provenance directories outside the plugin scan path.

| Instrument | Core controls | First musical trial |
|---|---|---|
| LOGOS | 2100 pitch, 2101 speech rate, 2102 whisper, 2103 formant shift, 2104 articulation, 2105 phrase program, 2106 gain | Melodic Recitation; hold MIDI note, edit authored phrase while stopped, audition; change speech rate and whisper |
| ARTICULUM | 2200 tongue front/back, 2201 height, 2202 lip round, 2203 aspiration, 2204 nasal coupling, 2205 pitch, 2206 gain | Tract Song; experiment with vowel movement and nasal coupling at low gain |
| POLYPHONEME | 2300 master gain, 2301 channel-1 lane, 2302 tempo sync, 2303 transport restart (now position reconstruction with fallback) | Paper Canon; audition lane 8, confirm authored delay, then full-score; use channels 1–8 and retakes |
| SEMANTIC VOICES | 2400 master gain, 2401 pitch shift +0..24 st, 2402 tempo sync, 2403 transport restart | Glass Door; edit stable-ID event timing and role style, audition revision/interruption and cancel |

Start with `Audition/Original/level-matched.wav` and `Audition/Performance/level-matched.wav` at low monitor level; raw reference/stems remain in Composition. The 18 standard presets include 16 original and two edited first-wave presets; Composition/Presets contains the four matching performance patches. Set tempo 120 BPM, import the edition's folded-light.mid, route four tracks, preserve eight POLYPHONEME MIDI channels. Disable tempo sync/transport restart for the supplied schedules. Save a new project; close and reopen it; compare phrase/lane/context state and render. No assertion of actual Element/Bespoke graph or stock host acceptance.

## Owner acceptance checklist

Record host/OS version, audio interface, rate, block size and exact package artifact. Test each individually, then four together. Verify scan and editor opening, all preset recalls, notes on/off, rapid repeated notes, audition/cancel, stopped edit/save/reload, loop/seek/tempo changes with valid transport information, live automation, two instances of each plugin and clean project reload. Report reproducible steps, expected/actual behavior, audio/video where convenient; not a requirement to do a formal perception study. In the event of a failure use the frozen distribution and archive receipts; do not silently reinstall a different version. SDK hosting does not prove simultaneous native DAW graph behavior.

## Remaining engineering gates

No new DSP changes are admitted during source reconciliation: master gain smoothing changes comparative raw output, musical-only seek detection needs a documented host timing contract, MIDI CC123/all-notes-off requires host mapping semantics and explicit tests, and async controller/editor lifecycle and multiple instances need targeted actual-host evidence. Preserve these as concrete corrective issues; do not assume generic smoothing fixes them. #832/#842 handle independent application-host corrective execution; no separate host implementation. An independent reviewer and owner acceptance are still required before any merge. New runtime changes require fresh exact-head module and collection qualification, with original M5 distribution kept as rollback. Source-build CI checks are separate from the already-qualified #843 package.

## Independent collection byte audit (FOUNDRY-006)

Both final actual outer archives independently downloaded and rehashed in this session. Nested CRC, path safety and exact complete membership: Windows 330/330 and Linux 327/327. All 77/108 Windows and 76/104 Linux upstream manifest entries and 37 composition entries per platform independently checked. Original x64 module identities and bytes verified against anchored upstream manifests. All 18 actual standard preset Comp chunks and original donor bytes checked per platform; 16 actual replay log receipts, 18 final native preset import receipts and four 47/47 validator logs per platform. Both level-matched mixes reconstructed sample-for-sample; reference mix max reconstruction delta Windows 7.450580596923828e-9, Linux maximum 1.4901161193847656e-8. No local module execution claimed. Collection exact source `778439ddcfbf705eace8576f409e25dadacf6c41`, tree `b4766f333aaff29142416993b5bd894c4e8a8554`, [4/4 campaign 46398346821](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346821) and [integrity 46398346921](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46398346921).

| Platform | Outer SHA-256 | Inner SHA-256 | Collection manifest SHA-256 |
|---|---|---|---|
| Windows | `4f39527e691f73a0758ef068c426cf502327cf36f4349621eb381680dd4bf26c` | `e657a3dec31076bc938330a74d48b80de4056a0d6a1ebf1717f5da5e946cdd2d` | `312d00434cf179413981bdf036d4b458b1784116f5201107aa683126c547918e` |
| Linux | `fe90f7ea9bb000df050aa2bba0f67fdea21531a4bd55a844b830a55f3ad9afac` | `605abb850c9a66114f8c4539abccdce65caed9e40d59d36b984a861095b48662` | `d0696cb5982c3cda7301bbdc1e93793d61e25b3ae8aa65102705cb87217597ef` |

No new research claim, listening acceptance or mainline promotion.
