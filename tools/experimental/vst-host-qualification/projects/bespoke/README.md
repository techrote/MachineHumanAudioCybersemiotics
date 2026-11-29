# Bespoke native audition projects

**Draft/HOLD · instrumented application evidence · owner audition still open**

This collection contains two independently audited native Bespoke projects produced by the actual
`ModularSynth`, `ModuleContainer` and `VSTPlugin` serializers in
[campaign 009](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46299303099).
The Windows common runner and a separate archive-only audit verified the declared
save, fresh-process restoration, audio, parameter, graph, generic-editor and
negative-control observations for both original stopped-save cases.
[Independent inspection 46304884426](https://github.com/techrote/MachineHumanAudioCybersemiotics/actions/runs/46304884426)
passed against the unchanged original artifact. This acceptance is limited to
those two instrumented-application cases and the explicit evidence boundaries below.

The saved graphs are deliberately small and useful as starting points:

| Project | Native route | Starting controls |
|---|---|---|
| [Golden Receipt](golden-receipt-stopped-state.bsk) | On-screen keyboard → Golden Receipt → stereo output | Motif shape 0, Missing onset 0, Span 0.5, Pulse width 0.5, Gain 0.5. |
| [Freeze Socket](freeze-socket-stopped-state.bsk) | Stereo input → Freeze Socket → stereo output | Rate/Depth/Mix 0.5, Hold off, Bypass off, steps A–D 0.25/0.5/0.75/1. |

Values above are normalized plugin parameters. These are individual instrument
and effect patches. A multi-plugin instrument-to-effect chain remains a separate
qualification target.

## Open and explore

Use a copy of a project for creative work so the original evidence file retains
its recorded hash. Install and scan the authentic matching Windows VST3 module in
Bespoke first, then open the copy with Bespoke's native project loader. The plugin
binary is not embedded in the project or supplied by this directory.

The source build used Bespoke
`e5195c38fdb2a7de5372a5e6d86fc63a0e433450` (v1.3.0) and JUCE 7.0.12
`4f43011b96eb0636104cb3e433894cda98243626`.
A compatible unmodified Bespoke application can be used for owner exploration;
opening these exports in that stock application is still an unperformed
qualification step.

The Golden Receipt project retains an enabled native on-screen keyboard and its
note cable. Pinned upstream `KeyboardDisplay::OnClicked` generates notes from
mouse clicks. The automated test used the same module's scheduled note-output
path and verified its exact VSTPlugin receiver. It did not perform a physical
mouse/keyboard audition. Open the plugin module's generic parameter editor to
explore the controls; the automated case separately changed and restored the
real “Missing onset” control.

Freeze Socket receives sound through Bespoke's native stereo input module.
Choose the desired audio input/source in the ordinary application before
auditioning it. The saved Rate starts at 0.5. The automated render also exercised
a declared later Rate change, and its generic-editor witness changed and
restored the actual Rate parameter after the core audio/state observations.
That later render/editor activity does not rewrite the saved starting project.

Bespoke's pinned `VSTLookup::GetPluginDesc` first compares the exact stored plugin
identifier, then supports a second match with the location-hash field removed.
This allows the same scanned plugin identity at a different owner installation
path without rewriting the native project. The qualification runner still
requires the exact acquired path, payload hashes and full runtime processor and
controller CIDs. Stock application's lookup fallback is not a substitute for
those checks, and an owner's installed module should be the exact authentic
artifact named in [COLLECTION.json](COLLECTION.json).

## Reproduce the projects locally

Follow the [host prerequisites and local instructions](../../README.md) first.
Windows Bespoke source builds need x64 CPython 3.12.10, an x64 Visual Studio
developer shell, the Windows SDK, CMake, Ninja and authenticated GitHub Actions
read access. The shared builder provisions its pinned source-built Mesa softpipe
runtime locally; no system OpenGL DLL or registry change is needed.

From the repository root in that developer PowerShell:

```powershell
$qualification = 'tools/experimental/vst-host-qualification'
python "$qualification/orchestration/build_host.py" --host bespoke --root .mhac-hosts/bespoke --output host-evidence/bespoke/host-build.json --jobs 2

python "$qualification/orchestration/campaign.py" --host bespoke --platform windows-x64 --host-receipt host-evidence/bespoke/host-build.json --request campaign-request.json --case golden-receipt-windows-48k-256 --output host-evidence/bespoke/owner-golden-001

python "$qualification/orchestration/campaign.py" --host bespoke --platform windows-x64 --host-receipt host-evidence/bespoke/host-build.json --request campaign-request.json --case freeze-socket-windows-48k-256 --output host-evidence/bespoke/owner-freeze-001
```

The request path is resolved inside the qualification directory by the campaign
runner. Each output directory must be new. A successful local case writes
`<output>/<case_id>/audition.bsk`, save/restore audio specimens, JSON/JUnit results,
and negative-control evidence. Keep the result and native project together.
A newer infrastructure checkout produces a new result; it does not reproduce
the historical implementation SHA merely by using the same case selector.

For the historical source behavior, use a separate checkout of
`1bb01ff70aad3fd08aaebcd3379be2529982da35`.
The source distribution remains frozen
`df0175aa80487423d3dc9048e98b5de3c2bb1ad5`, tree
`0bcde274891e2f7c4b2e28ee795376e418866d96`, Actions artifact
15268920483 from run 46157580690. The common runner verifies live producer
metadata and exact outer/inner ZIP and payload hashes before loading anything.
If that retained artifact is no longer available, do not substitute a rebuild
and call it the same witness.

## Evidence and boundaries

The original Windows hosting artifact is 15326251710 from job 141460596356,
673114 bytes, SHA-256
`cee84e05be604e24aa324da9842553c33c4127bb2471d2c35666af21f113099b`.
The native project bytes are unchanged exports:

| File | Bytes | SHA-256 |
|---|---:|---|
| golden-receipt-stopped-state.bsk | 2582 | 527abebf9a00a2d489dd300f6ec7ea56ad4add0139afb129ad1cbb496645c587 |
| freeze-socket-stopped-state.bsk | 2816 | 6dce2ef13c1b933e0ab9d47d3bdd93bff369371bb2503c6ed215e67aba33f720 |

Each original case has 375 real completed native plugin callbacks, 96000 frames
at 48 kHz/stereo, finite audio, restored parameter/topology identity, separate
save and restore processes, exact primary sample equality, and four specific
negative refusals. The archive audit independently parsed 63 members across
15 distinct invocations. Both selected cases were complete; all eight intended
negative refusals were verified. The three original active-state failures remain
adverse evidence, so the complete native campaign remains FAIL.

| Independently measured primary specimen | RMS | Peak | Save/restore maximum sample delta |
|---|---:|---:|---:|
| Golden Receipt | 0.006726826942893022 | 0.03938128426671028 | 0 |
| Freeze Socket | 0.0621681984595399 | 0.10000000149011612 | 0 |

Bespoke restores native parameter-slider values after plugin component state.
The audit decoded both sections independently: the embedded stopped-save
processor components still contain their default values, while the native
FloatSlider state contains the configured starting values and the fresh
application restores those values before rendering. This is actual host-level
state fidelity through Bespoke's native slider restoration. It is not a claim
that the embedded plugin snapshot alone captured the stopped edits.
Both VST3 current-program state sections are empty, as required by pinned JUCE7.

The first independent audit rejected the reader's mistaken expectation that
saved modules retain the legacy type name `vstplugin`. Pinned Bespoke converts
that construction alias to canonical `plugin` before native serialization.
The strict reader and its regression were corrected to require `plugin`;
the original project and application results were not changed. The corrected
run executed 10 admission, 7 reader and 21 auditor tests with no skips.

Campaign 009 did not record the complete primary plugin-input MIDI count/bytes
or a separately observed pre-save callback counter. Its six scheduled
instrument note dispatches are not a complete plugin-input inventory.
The original zero-MIDI active-save cases all remain FAIL because Bespoke's first
native callback received 17 native MIDI events; the pressure-message interpretation
is source-derived. The separate prospective
native-initialization protocol does not alter those historical results.

This directory contains native projects and receipts, with no host, plugin,
Mesa or font binaries. It grants no catalogue promotion, release, human listening
acceptance or permission to redistribute modified host binaries.
The frozen MHAC distributions and the infrastructure remain under their
respective existing HOLD decisions.

Source basis for the owner controls and path lookup:
[pinned KeyboardDisplay.cpp](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/KeyboardDisplay.cpp),
[pinned VSTPlugin.cpp](https://github.com/BespokeSynth/BespokeSynth/blob/e5195c38fdb2a7de5372a5e6d86fc63a0e433450/Source/VSTPlugin.cpp),
and [pinned JUCE PluginDescription.cpp](https://github.com/juce-framework/JUCE/blob/4f43011b96eb0636104cb3e433894cda98243626/modules/juce_audio_processors/processors/juce_PluginDescription.cpp).
