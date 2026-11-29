# Bespoke Windows campaign8 provider correction — independent review

## Actual adverse evidence

Authenticated campaign8 run `46294286126`, Windows job `141444717685`, artifact `15323672184` (33615 bytes, SHA-256 `c1b2fab23a10559dcd8a1a27cb5989a44febec6bd57584a572742e31c0296931`) reports `unexpected Mesa compiler language inventory`. Evidence inspection ran at `ef14ad7e546ef8de1e9ce57a53a3095012ed9a9f`, job `141452413564`; the Bespoke/Windows lane's archive inspection passed even though the overall inspector stopped on a separate Element cache-receipt assumption.

The authentic native build log reaches 443/443 linked Bespoke. Mesa setup then succeeds and adds MASM for its BLAKE3 source. The recorded compiler inventory contains exactly host/build × c/cpp/masm, with C/C++ ID `msvc`, MASM ID `ml`, version `14.44.35230.0`, assembler exelist `["ml64"]`, and the corrected exact MSVC `link.exe`. The prior provider accepted only C/C++, so its fail-closed inventory check correctly stopped before a graphics-provider PASS. No Windows OpenGL startup, MHAC instance or audio/state qualification follows from this build.

## Source-supported proposed correction

Independently reviewed provider blob `c4ff34ef1525904e003158b96b78021c4b9320b0` and tests blob `e8aca3d2a7e21ca67e40e97f8faeef11816d015f`:

- The selected compiler's directory must also contain regular, hashed `ml64.exe`, alongside cl/link/lib/dumpbin.
- That directory remains first in the subprocess PATH.
- The actual introspected machine and language sets must be exactly host/build and c/cpp/masm, with IDs msvc/msvc/ml and the Microsoft linker.
- Every observed compiler and linker invocation must resolve to the recorded regular file with its exact hash. Extra launch arguments, missing/extra languages, wrong IDs, shadow tools and changed bytes are refused.
- C/C++ native-file bindings remain intact. No native-file MASM binding is claimed.

This mechanism matches the [official Meson1.9.1 detector](https://github.com/mesonbuild/meson/blob/1.9.1/mesonbuild/compilers/detect.py): `detect_masm_compiler` hardcodes `ml64` for x86_64 and reuses the C compiler's linker. Its source Git blob is `f57957f0b6ab063d8f2252e7a5e1e6c1b6f3fe90`.

The two added tests cover exact language inventory and assembler substitution/tampering. Existing path-shadow and archive/link boundary tests remain. Mesa source archive, wheel/generator locks, build options, import allowlists, app-local loading and licensing boundaries are unchanged.

No concrete source-review blocker was found. The unavailable local executor prevents a new local test or Windows build claim. The prospective provider suite has eleven test methods; actual execution and real application graphics/module processing remain the next campaign's authority.
