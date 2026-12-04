# Harmonic Aperture modulation-fold mitigation (HOLD)

Refs #823 #885. Parent `9cfc93e74e46b0c145652618cdab4c2b34b16888`; consume independent witness 7389153372. AI-assisted author engineering, not independent review or human evidence. The existing runtime and all accepted source paths remain unchanged. These are executable alternative DSP laws, not adopted defaults or a new plug-in.

The normalization denominator contains absolute coefficient values, with derivative discontinuities at zero. A quadratic upper envelope for |b| in [-epsilon, epsilon] matches value and slope at the boundaries, is never smaller than |b|, and preserves the analytical unit output bound; it changes some stationary gains. Test epsilon .005/.02, an absolute 800-Hz Nyquist guard for higher harmonics, a cubic smoothstep ramp, and combinations. Smoothstep changes interrupted-control response and can worsen individual conditions. No threshold for acceptable folding has been authorized.

Linux GCC 14.2 C++17 O3, Python 3.13.5, NumPy 2.3.5: `python3 fold_experiment.py output` (new output directory). 24 conditions per variant: 8/16/48 kHz, four fundamental frequencies per rate, alternating opening commands at 100/400 updates/s, full rich colour. One second warmup and one second measurement. Run the same compiled law at 1x, 8x and 16x internal control/sample resolution while preserving base-rate harmonic selection, remove bins at/above base Nyquist from the periodic high-rate reference, and compare aligned base-rate samples. This is a same-law reference approximation, not an independent analytic implementation or pure alias isolation. Relative RMS residual (dB, not dBFS), worst per rate:

| Variant | 8 kHz | 16 kHz | 48 kHz |
|---|---:|---:|---:|
| Baseline | -58.85 | -67.15 | -81.34 |
| Rounded .005 | -59.96 | -68.46 | -83.19 |
| Extra guard | -58.77 | -67.15 | -81.34 |
| Guard + rounded .005 | -60.05 | -68.46 | -83.19 |
| Rounded .02 | -60.04 | -69.10 | -83.59 |
| Smoothstep | -58.77 | -67.95 | -82.09 |
| Smoothstep + rounded .02 | -63.79 | -73.99 | -88.38 |

Rounded .02 improved 12/24 and was unchanged in 12/24, with up to 0.541 dB excitation RMS loss in this finite campaign. Smoothstep + rounded .02 improves worst residuals but worsens the 8 kHz/200 Hz/100 updates/s case by 2.37 dB; it changes interrupted ramp response. Extra guard alone worsens a case by 10.04 dB. Preserve all results. Recommend rounded .02 for further scoped evaluation, not automatic adoption. The smoothstep combination is not a universal correction.

For actual engine trials, use stage.py to generate an isolated tree, then replace only that tree's aperture_runtime.hpp with the generated variant. Native six-rate performance and planar probes (GCC/Clang O3, GCC UBSan planar) pass for baseline, rounded .02 and smoothstep + rounded .02; disabled legacy parity 202050 frames per variant (GCC O3, first section of engine_probe.cpp before stationary-donor comparison). The prior dense render remains exact for baseline; both changed variants give exact GCC/Clang waveform hashes. Rounded .02 changes full-engine composition RMS by -0.01075 dB and combined variant +1.45165 dB. No universal loudness/RT, pitch-transition, SDK, host, Windows or human-audition claims. Reproduce via existing probe commands and separate output directories; no mutation of frozen donors. Candidate defaults remain unchanged; genuine SDK integration and independent qualification remain mandatory.
