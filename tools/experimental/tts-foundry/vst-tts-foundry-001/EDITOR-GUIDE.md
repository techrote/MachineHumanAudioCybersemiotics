# MHAC VST-TTS-FOUNDRY-002 Editor and Audition Guide

## Scope

This guide covers MHAC LOGOS and MHAC ARTICULUM version 0.2.0. Both retain the processor/controller class IDs and the seven original parameter IDs from VST-TTS-FOUNDRY-001.

## LOGOS

LOGOS remains a harmonic/formant speech synthesizer. Its editor adds authored phrase state without replacing the original automation parameters.

The text field accepts arbitrary supported text. **Compile + Apply** compiles the text outside the audio thread and transfers a fixed-size versioned phrase document to the processor. **Audition** applies the phrase and starts an internal test note. **Cancel** stops authored phrase playback. **Loop** switches between one-shot and repeating phrase playback.

The phoneme field is an explicit pronunciation override. Supported tokens are shown in the editor. A non-empty phoneme field replaces the text-derived phone sequence while retaining the source text in project state.

The per-phone timeline fields edit a phone by zero-based index. Duration is expressed in milliseconds, stress in the bounded -100..100 domain, and pitch in cents. These edits are saved with the phrase.

Four phrase preset slots are available inside the controller. The component project state stores the active authored phrase; controller state stores the user phrase preset bank. Accepted authoring commands are staged into component state immediately, so saving while processing is stopped does not require an extra audio block to capture the edit.

## ARTICULUM

ARTICULUM remains a bidirectional 24-section vocal-tract waveguide. The automatic planner is a simplified computational vocal anatomy, not a calibrated physiological model.

The editor accepts text and explicit phoneme overrides, then plans coarticulated tongue position, tongue constriction, lip rounding, glottal excitation, aspiration, nasal coupling, frication, closures/releases, effort and pitch trajectories. **Plan + Apply**, **Audition**, **Manual mode** and **Loop** parallel LOGOS's phrase controls.

The blue 24-section tract display is an interactive view of the tract geometry used by the waveguide. Drag horizontally to move the principal constriction and vertically to change constriction height. Direct manipulation cancels the current automatic trajectory and returns ARTICULUM to manual parameter control. `AR03` project state retains the exact automatic trajectory so trajectory-level edits are not silently regenerated or discarded on save/reload.

## MIDI behaviour

Both instruments use bounded monophonic last-note priority. Note IDs are honoured when supplied by the host. Releasing an older note does not terminate a later active note. If the current note is released while an older note remains held, ownership falls back to that older note. Velocity-zero note-on is treated as release.

## State compatibility

LOGOS accepts legacy `LG01` state and writes authored `LG02` project state. ARTICULUM accepts legacy `AR01` and phrase-derived `AR02` state, and writes `AR03`, which preserves the exact authored articulation trajectory as well as the phrase. Original parameter IDs and plugin class IDs are unchanged.

## Windows audition utility

The qualified Windows package includes `mhac_tts_audition.exe`. It hosts the supplied VST3 module directly, applies authored state and renders a WAV without requiring a DAW.

Run these commands from the extracted package root. See `DISTRIBUTION-GUIDE.md` for Linux, prerequisites, verification, installation and conservative audition copies.

Example:

```powershell
.\Utilities\mhac_tts_audition.exe ".\MHACLogos.vst3" logos "the word grows a mouth" ".\logos.wav" 57 3
.\Utilities\mhac_tts_audition.exe ".\MHACArticulum.vst3" articulum "the word grows a mouth" ".\articulum.wav" 57 3
```

Arguments are: VST3 bundle, `logos` or `articulum`, phrase text, output WAV, optional MIDI note and optional duration in seconds.

## Evidence boundaries

A successful validator run, finite PCM, resonance measurements, or the supplied WAV specimens establish implementation and execution properties only. They do not by themselves establish intelligibility, naturalness, physiological validity or semantic effectiveness.
