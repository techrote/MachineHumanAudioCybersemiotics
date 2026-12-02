# Phonetic formant morph 001 — Draft/HOLD
Refs #823. A creative signal-processing interpretation, not a formal phonetic classifier or human experiment. Separate from POLYPHONEME producer source and collection branches.

The stereo core uses two fixed banks of three complex resonators per channel, 12 ms smoothing for the wet and morph targets, bounded finite input and convex output mixing. It can be driven by per-sample automation; the included offline renderer uses a 0.4 Hz cosine morph and 85% wet. Frequencies are illustrative vowel-like formants, not calibrated speech models. The resonant path is deliberately attenuating; no loudness compensation or claim of subjective improvement.

Build and self-test (GCC or Clang):

```
g++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off -Wall -Wextra -Werror -pedantic formant_morph.cpp -o morph
./morph
./morph input.raw output.raw
```

Input/output are native-endian float32 interleaved stereo, 48 kHz; on tested x86-64 Linux this is little endian. The CLI is offline only; Morph::tick is fixed-memory, no file access or allocation. Call prepare off the audio thread before processing. No plugin, SDK build, automation mapping or host audition is claimed. Tests cover 16, 44.1, 48, 96 and 192 kHz; finite/bounded output, stereo isolation, exact dry output from reset, arbitrary partition parity, impulse decay and frequency contrast. GCC/Clang O0/O3 and GCC UBSan pass. A real SDK VST3 integration is a separate next step and must preserve original waveform identities.

Native preview pairs were rendered from the archived #870 Linux actual-module temperament WAVs (ModuleSpecimens/TemperamentRaw/), not new VST3 renders. Donor head 15b229181d914eaa5d13dbc9ee1cfca60309fca9. Archive SHA256 1f6eb07af40ed3da70d784e8e27f66312be5b15a2a4db355e5f3236890c73b8d. Nineteen Lanterns input WAV SHA256 3b52eb18cb97065532ba2461eb2f5ad3bea5a7276b6bf34a603823c9963e2248; raw output aac6197dedf428643bc19bcf5792906537378819256423bb786546eaa94a1264. Thirty-One Glass input WAV SHA256 15375b1ad983547107978d388ac95471c78bb53f43156ecc852e289632257eb2; raw output 6a52d4a1f535286bf0aac7e8511d0a4b5f8a028de752e797b8e70222db4d9fe3. Both preview copies in each pair use one common gain to bring the dry peak to -12 dBFS. Wet RMS is roughly 12 dB below dry. Owner ZIP SHA256 bf5e5dae810a7df1aa5a37b287365387af00d6ef2d4c581873ec16a43dbbb169. No human audition was performed. AI-assisted implementation.
