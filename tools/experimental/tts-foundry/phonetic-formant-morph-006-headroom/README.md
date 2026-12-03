# Stereo-linked headroom alternative (Refs #823, #876) — Draft/HOLD

Creative signal-processing alternative, not a correction to the intentional donor clamp. Exact parent #876 108a35030114de488bdb917ef5718c46a9fae25b; `insert.hpp` blob 5e792a920036990072f269b9481c4930a790448b; #875 `formant_morph.cpp` blob 688968b965009896b377595ed3656be6b774ab20. Motivation: #876 independent review comment 7365012636. No changes to the original DSP, wrapper, state format, plugin IDs or catalogue. New class is a separate compile-time selection, not a new host parameter.

For finite, bounded pre-clamp stereo values and engagement a in (0,1], compute p=max(abs(L),abs(R)), knee=1-.25*a, span=.23*a. Below knee return unchanged samples; above knee the common scalar is (knee+span*(p-knee)/(span+p-knee))/p. At full engagement the knee is 0.75 and the asymptotic ceiling is 0.98. During transition ceiling approaches unity; settled bypass preserves input bits, including nonfinite or overrange values. The protection is instantaneous, not an oversampled true-peak limiter. It can create harmonics and interchannel modulation. No automatic gain normalization, latency claim beyond the sample-local formula, or guaranteed perceptual improvement. Initial prototype used an output crossfade and an incorrectly global 0.98 assertion; discarded after measured transition peak 0.995044. Final implementation moves the knee and ceiling with engagement instead, testing the settled ceiling separately.

## Reproduction (native Linux x64)

At the pinned parent, use the exact `prepare_core.py` from `../phonetic-formant-morph-003-insert` to extract the #875 core. See parent README for its arguments. Compile from this directory with the donor include directory and extracted header directory in include paths. In the flattened owner archive, both headers are supplied:

```
c++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off headroom_test.cpp -o probe
./probe
```

Actual GCC 14.2 O0/O3, Clang 17 O0/O3 and GCC UBSan O2 all pass at seven rates (16, 32, 44.1, 48, 88.2, 96, 192 kHz). Every configuration: 168000 low-amplitude stereo frames match donor bit-for-bit, legacy policy equals donor also on the full-scale tests; 87073 legacy rail channel samples vs zero across seven one-second resonant fixtures; at 48k 9148 vs zero, settled peak .87961322, transition-inclusive peak .99620664. Bypass preserves signed zero and NaN witness; invalid setup refusal; common scalar ratio sweep. These are bounded native tests, not SDK, comprehensive allocator, CPU or Windows qualification.

`probe --render` consumes native little-endian float32 stereo PCM from stdin and emits interleaved donor L/R and alternative L/R float32 frames on stdout (Linux tested only; not a Windows binary-stream contract). Use fresh destination names. 4x wet gain, 85% wet, .4 Hz morph. Two five-second inputs are the prior common-gain 16-bit audition copies of Nineteen Lanterns and Thirty-One Glass, not the unattenuated original SDK captures. Both outputs exactly match legacy for 480000 frames combined. Synthetic five-second 800 Hz asymmetric stereo stress changes 36141 frames, reduces 4208 rail channel samples to zero; peak 1 to .99623436 and RMS .360783 to .348372. Audition WAVs have common 0.35 output gain; numerical receipts refer to raw pre-preview floats. No listening claim.

HOLD: actual SDK 3.8.0 build and host evidence unavailable; no SDK wrapper extension. Mergedown to review alternative independently and decide whether it warrants separate parameter/state design after native adapter compilation. Preserve legacy as-is, including expected clamp and meter behavior. No promotion or human-evidence claim. AI-assisted authored engineering, not independent review.
