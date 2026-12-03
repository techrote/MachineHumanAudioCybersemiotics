# MHAC — Harmonic Aperture excitation laboratory (Draft/HOLD)

Refs #823. Source study: POLYPHONEME at c675ecaf64e76e6565e485f21aa0a45e25aa8a8e, foundry.hpp blob d3a8f05cd8ff0c10c4dbb0134ef166c2c2013c44, lines 57–59 and 228–237. The existing three-harmonic excitation is preserved as a reference expression. The optional 24-harmonic pulse-coefficient family adds opening-dependent spectral variation with the same frequency taper and normalized bounded amplitude. It is a creative synthesis component, not a physiological glottal model. No existing engine, parameter IDs, state, catalogue, or SDK sources changed.

The caller owns phase and control smoothing. At valid inputs and zero colour the reference expression is exact; this is not full-engine waveform qualification. Stationary harmonics taper from .40 to .45 of sample rate. The per-sample function has at most 24 recurrence iterations; actual host callback CPU, modulation sidebands, gain matching and full-engine integration remain unqualified.

## Reproduce

`g++ -std=c++17 -O3 -Wall -Wextra -Wpedantic -Werror -fno-fast-math -ffp-contract=off probe.cpp -o probe`

Run `./probe` for tests and `./probe chorale` for two 288000-frame little-endian stereo float32 raw recordings at 48000 Hz (use a fresh directory; the specimen writer replaces its own output names). The four-voice original chorale uses a separate illustrative resonator bank, not the full POLYPHONEME engine. The two modes share pitch, envelope and spatial schedules. Preview PCM16 WAVs use common gain 4; no separate loudness normalization.

Executed GCC/Clang O0/O3 and GCC UBSan: seven sample rates, 70000 exact valid-input legacy comparisons per configuration, bounded/finite output and invalid-input refusals. Coherent stationary DFT at 200 Hz shows 10.5874% spectral energy above third harmonic; at 7900 Hz only permitted bins retain energy (outside fraction 1.28874e-27). Both raw renders reproduce exactly between GCC O3 and UBSan. Rich specimen RMS .01086745 vs legacy .01985653, a material level difference; loudness matching remains open. No SDK, Windows, host, RT budget or perceptual qualification. AI-assisted author engineering.
