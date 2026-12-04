# Harmonic Aperture — native performance automation (HOLD)

Refs #823 #885. AI-assisted creative synthesis extension, not human evidence. Exact parent b0213e6b19c881cf836984934748b0e74a903ded; staged from the previous #885 hash-verified prefixes, using the unchanged staging script and engine. No SDK, VST IDs, state format or catalogue changes. `Performance` owns the actual native engine, merges independent normalized colour and opening control lanes at exact offsets, coalesces duplicate points last-wins, and issues one coherent target update per offset. The donor's 10ms ramp remains the smoothing law; dense retargeting is not interpolation of host automation points. Preflight validates both queues before audio or target mutation. Zero-frame calls may flush offset-zero points without advancing time. Limits: 8192 frames and 8192 points per lane, valid disjoint caller buffers, externally serialized lifecycle and events; note events must be dispatched by the caller between blocks. Parameter values returned are targets, not instantaneous smoothed values. No persistence or host state mapping yet.

From package root:

```
python3 src/stage.py build --verified-prefixes staged
g++ -std=c++17 -O3 -ffp-contract=off -Ibuild/vst-tts-foundry-003 src/performance_probe.cpp -o performance-gcc
./performance-gcc output.raw
```

Linux x64 GCC 14.2 O3, Clang 17 O3, GCC UBSan O2 PASS. Six rates 8/16/44.1/48/96/192k: 4096 stereo frames per rate exactly match a direct sample-wise engine oracle and 127-frame partitions; malformed queues leave audio/targets/timeline untouched; zero-frame flush and reset pass. Dense two-lane sample-rate automation over 288000 frames at 48k in 256-frame blocks (8 voices initially) rendered identical raw float64 SHA256 across three builds: 31f7e2e2670f30dc3a0c61e590ff015a8d5df940e1adc571a242a1e2c0e80791. Preview stereo PCM16 with common 4x gain. Mean/worst times recorded in receipt; Clang worst exceeded the 5333us nominal callback period in this shared environment. No deadline guarantee or allocation trap, actual VST SDK/host/Windows execution, or human listening claim. Prior #885 and #871 receipts remain separate.
