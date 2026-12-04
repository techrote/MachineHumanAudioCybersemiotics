# Harmonic Aperture zero-frame flush correction (Draft/HOLD)

Refs #823 #885; author-side AI-assisted engineering, 3 December 2026. Exact parent `de21c0eecbe186c3c2cd43389c01e8f73ecd3941`. Consume Mergedown's [assigned source defect](https://github.com/techrote/MachineHumanAudioCybersemiotics/pull/885#issuecomment-7393625479). The [pinned SDK interface](https://github.com/steinbergmedia/vst3_pluginterfaces/blob/31d6eeba6daaa3e2a8bfbe3e7a90ca0b7fbfbc1c/vst/ivstaudioprocessor.h) permits a zero-channel descriptor during parameter flush. Admit that shape only at zero frames; publish zero silence bits for an empty descriptor. Existing zero-frame no-descriptor and stereo-descriptor paths, positive-frame checks, state, IDs, engine and SDK lock otherwise unchanged. Positive-frame inactive output with null sample addresses is a distinct unresolved contract/design item, not repaired here.

The probe extracts the exact `Processor::process` method body, changing only its declaration to an ordinary local method, and compiles it with explicitly local host-interface test doubles plus the actual native HostBridge/Performance and pinned staged engine. Not SDK ABI, SDK compilation, validator, actual host or independent evidence. Baseline adapter blob `381d61881e5a21b37be6f41a341397958875b9dd` fails with `valid flush shape rejected`; corrected blob `002460c45cc9dfcfd08c5f86ca4cc195a1f5966b` passes. Each GCC 14.2 O2, Clang 17 O2, and GCC UBSan O2 run: 36 cases (six rates, two formats, three descriptor shapes), 9,216 bit-exact stereo frames versus direct native bridge, 180 invalid attempts refused. Warm voice, pending APST recall, host offset-zero opening automation wins, exact readback, zero-channel silence mask 0 vs stereo mask 3, and post-flush audio matches a reference that applies recall at the next sample without a flush. Invalid mono/null descriptor, positive-frame zero channels, invalid automation offset and zero-frame note are refused. Native prior CMake/CTest bridge regression 1/1 PASS. No real-time deadline, listening, human, Windows or SDK claim. Preserve original adverse folding and timing evidence.

From extracted package root:

```sh
python3 src/stage.py generated --verified-prefixes staged
python3 src/flush_probe.py generated
python3 src/flush_probe.py generated --cxx clang++
python3 src/flush_probe.py generated --ubsan
```

From a repository checkout, use `stage.py generated --checkout /path/to/MHAC` instead; paths to generated directory are caller-controlled. Run prior bridge CMake/CTest as in ADAPTER.md. For negative control supply `--adapter /path/to/parent/aperture_vst3.cpp` (extract from the exact parent or packaged `baseline/`). Require actual exact SDK 3.8.0 build and host flush/state/activation/bus tests; no new workflow, no catalogue dependency, no promotion. Mergedown owns combined admission; Independent Host owns independent application qualification.
