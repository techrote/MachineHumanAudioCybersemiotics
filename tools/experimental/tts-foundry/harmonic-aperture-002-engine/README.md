# Harmonic Aperture 002 — Polyphoneme engine derivative (Draft/HOLD)

Refs #823 #883 #871. AI-assisted creative synthesis experiment, not physiological/human evidence. Frozen #883 and #871, plugin IDs, serialization and catalogue are untouched. stage.py extracts hash-verified Polyphoneme and phonetic authoring prefixes (omitting SemanticVoices/unrelated phrase editing) from exact #871 c675ecaf64e76e6565e485f21aa0a45e25aa8a8e. It generates a separate AperturePolyphoneme with five exact anchors. Local execution used the verified prefixes, not the checkout route. Original Polyphoneme compiled beside the derivative as oracle.

Audio-owned set_aperture controls share 10-ms linear colour/coefficient interpolation across all voices; coeffs computed only for new opening target, retarget from current values, 24 harmonics maximum, 40–45% sample-rate taper. Zero colour exact, reset/adoption disables, breath lanes omit rich excitation. No gain normalization beyond L1 bound. Lifecycle/control calls require external serialization. Full allocation instrumentation not executed.

Reproduce from this directory with exact objects available locally:

```sh
python3 stage.py build --checkout /path/to/MachineHumanAudioCybersemiotics
g++ -std=c++17 -O3 -ffp-contract=off -Ibuild/vst-tts-foundry-003 engine_probe.cpp -o engine_probe
mkdir renders
./engine_probe renders bench
```

Linux x64 GCC 14.2 O0/O3, Clang 17 O3, GCC UBSan O2: PASS. 202050 disabled bit-exact stereo frames/build at 8/16/44.1/48/96/192 kHz, deterministic rich output, pressure, stealing, release silence, invalid controls refused. Steady #883 numerical max error 2.22044604925e-16, 61440 comparison points. Two native 288000-frame renders repeated at exact raw hashes: legacy f03f1f6289b2bf7bcc517eeb7c3995dc505576f24a8d25874b3ebf1c9262ed1c; rich 41124f64e4fdc7f1c2d54e4585d4ac602ad49b1d6f866f318ed488685d60df67. Common preview gain 4, rich RMS -3.76 dB relative to legacy. Shared Xeon 8573C three paired 48k-frame eight-voice runs median 42.223/56.350 ms legacy/rich, not host deadline or comparable to #883's 32-oscillator benchmark. Owner ZIP SHA256 e1853b42cb801cf1161d457ffe794bae56f0ed1e3aa8cace6f205f08faae9311.

Authenticated #870 Linux producer archive 15629691580 (SHA256 4fb3c347e1f04505597e46110cc326705e3e1037449e31533e81f458f2b73d12); Pedalboard 0.9.23 scan failed, ldd shows missing libxcb-cursor.so.0. No SDK execution credited. Exact SDK 3.8.0 compilation, host mapping/persistence, modulation sidebands, worst-case callback budget, independent review, Windows and owner audition remain HOLD. No promotion.
