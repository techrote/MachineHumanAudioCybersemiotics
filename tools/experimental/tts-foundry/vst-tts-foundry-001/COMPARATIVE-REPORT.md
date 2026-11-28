# MHAC VST-TTS-FOUNDRY-002 Comparative Synthesis Report

## Executive summary

VST-TTS-FOUNDRY-002 advances LOGOS and ARTICULUM from fixed prototype voices toward authored musical speech instruments while preserving their distinct synthesis models. LOGOS uses a harmonic source shaped by formant envelopes. ARTICULUM uses a bidirectional 24-section waveguide with text-derived articulatory trajectories and direct tract manipulation.

The main corrective work addresses three independently identified defects: post-note-off aspiration in ARTICULUM, note-off events that ignored note identity in both wrappers, and ARTICULUM tract acoustics that changed with the host sample rate.

## DSP corrections

ARTICULUM now applies aspiration through the same bounded excitation envelope as glottal excitation. Note-off starts a finite release followed by bounded tract decay, and the engine clears to exact silence at the declared tail boundary.

Both VST wrappers use bounded last-note-priority monophonic ownership. Note IDs are respected where available; repeated anonymous pitches use stack-like ownership; velocity-zero note-on is release; transport/lifecycle resets clear ownership.

The waveguide now advances at a fixed 48 kHz internal synthesis rate. Host rates are converted through bounded resampling, so one tract section no longer corresponds to one host sample. Qualification measures tract resonance consistency at 44.1, 48, 88.2 and 96 kHz in addition to checking finite output.

## LOGOS authoring

LOGOS now stores a versioned phrase document containing source text, compiled or explicitly overridden phoneme sequence, per-phone duration, stress and pitch, one-shot/loop mode and a monotonic generation identifier.

Controller-to-processor phrase transfer is fixed-size and latest-wins. Apply, audition and cancel are explicit commands. Rejected, accepted, superseded and cancelled outcomes are explicit. Linguistic compilation stays outside the audio thread.

The VSTGUI editor exposes text authoring, explicit pronunciation overrides, timeline edits, audition/cancel and four user phrase preset slots. Legacy `LG01` state remains readable; authored project state is `LG02`.

## ARTICULUM articulation

The planner maps the authored phone sequence to bounded trajectories for tongue front/back position, tongue height, lip rounding, aspiration, nasal coupling, voicing, fricative excitation, closures, effort and pitch. Frames are interpolated for coarticulation and drive the actual 24-section waveguide.

Plosives create closures and release impulses. Fricatives inject localized noise excitation. Nasal phones increase nasal coupling. Direct tract manipulation remains independent of automatic phrase playback and returns the processor to manual mode.

This model is intentionally described as computational vocal anatomy. It is not presented as a calibrated anatomical or physiological simulation.

## Comparative corpus

The native corpus uses the same nine cases for both instruments:

1. ordinary speech;
2. a question;
3. consonant contrasts;
4. vowel contrasts;
5. explicit phonemes;
6. melodic recitation;
7. whispering;
8. an artificial utterance;
9. sound poetry.

The build emits a TSV manifest and paired WAV files. The actual-loaded-module qualification also renders spoken and musical LOGOS and ARTICULUM WAVs from the distributable VST3 modules.

These artifacts support comparative listening and regression review. No claim of intelligibility, naturalness or semantic success is inferred solely from spectral or PCM evidence.

## State and compatibility

The original VST processor/controller class IDs and original parameter IDs remain unchanged.

LOGOS migrates legacy `LG01` state to `LG02` authored project state. ARTICULUM reads legacy `AR01` and phrase-derived `AR02` state and writes `AR03`, which serializes both the phrase and the exact articulation trajectory. This prevents customized trajectories from being silently regenerated or lost. Standard VST3 preset files are generated with the original processor class IDs.

## Qualification model

The suite covers native Linux/Windows execution, ASan/UBSan, SDK validator, actual-loaded-module rendering, note-off silence, overlapping MIDI ownership, 44.1/48/88.2/96 kHz operation, multiple block sizes, resonance consistency, malformed state, nonfinite automation, processing stop/restart, package extraction and module reload.

The editor qualification creates the actual VSTGUI editor on both platforms. On Windows it additionally attaches the editor to a hidden native HWND, exercises editor commands, verifies component-state capture while processing is stopped and before the next audio block, and, for ARTICULUM, performs a tract drag that must generate host parameter edits and return the instrument to manual mode.

## Remaining evaluation boundary

Automated qualification cannot replace human listening for pronunciation quality, intelligibility, expressive usefulness or the balance between recognizable speech and deliberately nonhuman vocal character. Those remain owner/listener evaluation tasks before catalogue promotion.
