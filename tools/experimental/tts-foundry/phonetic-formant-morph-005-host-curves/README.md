# MHAC #823 — Formant Insert host-linear automation (Draft/HOLD)

Corrective child of frozen #881 `6846d6c0c1ed3e302023ba6d6b11772805c175ef`. #880 and #882 remain separate. This is a creative phonetic spectral effect, not evidence of human perception. The pinned [SDK 3.8.0 queue contract](https://github.com/steinbergmedia/vst3_pluginterfaces/blob/31d6eeba6daaa3e2a8bfbe3e7a90ca0b7fbfbc1c/vst/ivstparameterchanges.h#L35-L75) specifies linear segments and an implicit preceding point at offset -1. The existing prospective adapter passes sparse queues to a stepped native API, making audible output depend on the host's partition. The native stepped API was intentional and remains the default. The SDK wrapper explicitly selects HostLinear for continuous IDs 3101–3103, while bypass 3100 retains discrete transitions. Bounded cursors use the last target, exact endpoints, last duplicate at the same offset, hold after the last point, and unchanged zero-frame flush. Existing smoothing, IDs, FM01 wire, recall mailbox, DSP and headroom policy remain unchanged. A recalled target supplies the implicit offset -1; an offset-zero automation point overrides it. No dense temporary automation buffers.

## Reproduce from a pinned checkout

Prepare a directory `source` containing the exact six files pinned by `stage_curves.py`: `automation.hpp` and `vst3.cpp` from `../phonetic-formant-morph-004-vst3`, `live_state.hpp` and `stage_live.py` from `../phonetic-formant-morph-005-live-recall`, `formant_morph.cpp` from `../phonetic-formant-morph-001`, and `insert.hpp` from `../phonetic-formant-morph-003-insert`. Use the supplied `source` directory if running the owner capsule. Run from this candidate directory (GCC/Clang):

```sh
python stage_curves.py source original --baseline
python stage_curves.py source corrected
c++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off -Ioriginal -DBASELINE curve_test.cpp -o before
./before  # expected exit 1: original host curve discrepancy
c++ -std=c++17 -O3 -fno-fast-math -ffp-contract=off -Icorrected curve_test.cpp -o after
./after   # expected exit 0
```

On Windows MSVC, use a developer command prompt, `cl /std:c++17 /EHsc /O2 /fp:precise /Icorrected curve_test.cpp /Fe:after.exe`, then `after.exe`. Windows execution is not claimed. The staging script authenticates all six Git blobs before creating an output directory; the intermediate generated wrapper must match #881 blob `fb174308e618fe9cc82889b367e09daea52c9fe0`. Corrected automation header blob `468814f3148eac177ef05c232a2f939372244331`; corrected wrapper `e6196c5166952a01a5ac3c59f007ed25fa26bac4`.

## Executed author evidence, 4 December 2026

Actual Linux C++ DSP (GCC 14.2 O3, Clang 17 O3, GCC UBSan O2), five rates from 16 to 192 kHz, stereo float32. Each run compares an independently calculated dense dyadic target oracle, sparse whole block and eight sparse sub-blocks for 2048 frames per rate. Original 10240/10240 sparse/dense and 9605/10240 sparse/partition differing stereo frames. Corrected zero in both comparisons, with matched meter peak and rail counts. Discrete bypass, warm FM01 recall with explicit offset-zero override, duplicate-last, non-dyadic warm-recall example, hold, zero-frame flush, maximum 4096-point duplicate queue, one-sample endpoint, malformed/out-of-range/nonfinite and duplicate-queue refusal pass. At 48 kHz legacy native step output is byte-identical before/after. Ordinary C++ new/new[] trap covers native callback tests, not malloc/aligned allocation or SDK callbacks. The 48 kHz maximum original sparse/dense error is 0.0665877 full scale; this is a finite synthetic witness, not a listening claim or universal bit-exact arbitrary-ramp guarantee.

## Actual SDK producer (still HOLD)

Use one exact corrected staging output, copy the complete original #880 `phonetic-formant-morph-004-vst3` directory to a new build source directory, then replace only its `automation.hpp`, `vst3.cpp` and add `live_state.hpp` from the corrected output. Keep its CMake, original SDK lock, tests and resource rules. Configure with absolute pinned `-DDONOR=<formant_morph.cpp> -DINSERT=<insert directory> -DMHAC_BUILD_VST3=ON -DMHAC_VST3_SDK=<clean recursive official SDK 3.8.0 build 66 checkout>`. Build actual `MHACFormantInsert` and official `validator`, run validator, preserve license/SDK lock and validate a clean extracted standard VST3 bundle. Do not install both #880/#881 and this derivative simultaneously (identical class IDs). Independent Host Qualification must exercise actual continuous automation, discrete bypass, FM01 recall and meter/state/lifecycle in a real SDK host. This wrapper is generated but not compiled against the SDK here. No Windows, SDK, host, hard real-time, formal review, promotion or physical/audition acceptance. No change to the frozen candidates or 21-plugin catalogue. AI-assisted engineering.
