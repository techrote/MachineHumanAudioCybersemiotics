# Harmonic Aperture inactive stereo output (Draft/HOLD)

Refs #823 #885. AI-assisted author correction, 3 December 2026; exact parent `1a4f4c491fc6eda65e6c4221782e0e91d62acb8a`. The pinned SDK `ivstaudioprocessor.h` (31d6eeba6daaa3e2a8bfbe3e7a90ca0b7fbfbc1c, blob 2a5428ceb3fd532a1e509a4a6a6dae4cda5191a3) permits null individual sample addresses for inactive buses, but requires a channel-pointer array and matching bus arrangement. For positive frames on an inactive stereo output, process the normal event and recall queues into two preallocated 8192-frame float32 discard arrays (64 KiB per processor). Do not dereference host sample addresses or assert silence of unwritten buffers. Missing pointer array still refuses. Active output and zero-frame flush paths are unchanged. This chooses continuous synthesis time during bus inactivity rather than pausing or resetting voices. Float32 discard conversion does not affect internal double synthesis arithmetic.

The extended `flush_probe.cpp` reuses the actual source-body harness and pinned native engine. Parent FAIL `valid inactive output rejected` after 36 valid flush cases. GCC 14.2 O2, Clang 17 O2 and GCC UBSan O2 each PASS: 108 inactive cases (six rates, two formats, three pointer shapes, 1/127/8192 frames), 27648 bit-exact stereo frames before/after bus inactivity, 432 invalid attempts refused. Pending APST recall, offset-zero and last-sample automation, note-off and note-on during inactivity, preserved sentinel host memory, nonzero reactivated voice, exact subsequent render versus direct native bridge, missing pointer array and malformed automation refusal, active null sample address refusal. Previous 36 flush cases/9216 exact frames/180 refusals per build retained. Native CMake/CTest 1/1 PASS. This is not actual SDK ABI/build, validator, independent host or Windows qualification. No changed engine law, class IDs, state format, frozen donors, catalogue or workflow. Actual SDK 3.8.0 checkout unavailable in this runtime; no substituted SDK. Prior deadline and spectral adverse results remain.

Reproduce from extracted package root with Python 3 and C++17:

```sh
python3 src/stage.py generated --verified-prefixes staged
python3 src/flush_probe.py generated --adapter baseline/inactive-parent.cpp # expected exit 1
python3 src/flush_probe.py generated
python3 src/flush_probe.py generated --cxx clang++
python3 src/flush_probe.py generated --ubsan
cmake -S src -B native -DAPERTURE_GENERATED="$PWD/generated" -DCMAKE_BUILD_TYPE=Release
cmake --build native
ctest --test-dir native --output-on-failure
```

Use `stage.py generated --checkout /path/to/MHAC` for the exact repository donors. Next: actual SDK build and validator/host tests for activation, deactivation, null inactive sample addresses, state recall and subsequent audio; independent review and callback deadline qualification. No promotion. Mergedown retains combined catalogue; Independent Host retains application qualification.
