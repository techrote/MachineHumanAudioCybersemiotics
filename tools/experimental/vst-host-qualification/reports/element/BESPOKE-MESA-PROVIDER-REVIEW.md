# Bespoke Windows Mesa provider: independent cross-review

**Disposition: reviewed candidate for a bounded CI experiment. Actual Windows
Mesa compilation, loaded-library identity and Bespoke plugin processing remain
unwitnessed at this checkpoint.** Element implementation remains frozen.

The Element specialist performed this read-only review of the
[provider](../../adapters/bespoke/provision_windows_opengl.py),
[dependency lock](../../adapters/bespoke/windows-opengl-lock.json), native
loaded-module observations and common runtime-library gates. Exact reviewed
file hashes and executed probe outcomes are recorded in
[the review receipt](bespoke-mesa-provider-review.json).

## Source and archive evidence

The independently hashed official Mesa 26.2.8 archive matches
`58878dbad3a4bf7ec29639f5db8e2905631a52169729282a2f2614adf3cecbcf`.
All ten symlink names **and targets** exactly match the reviewed omission map.
The extractor skips those specific links, never follows them, and rejects an
unexpected link; it does not permit arbitrary symlinks. Regular source and tool
payloads are inventoried and rehashed after building.

Independent synthetic probes refused traversal, absolute/drive paths, Windows
ADS syntax, backslashes, reserved device names, trailing aliases, an unexpected
tar symlink, a tar hardlink and a ZIP case collision. The actual pinned source
and generator archives were also exercised by the Bespoke specialist.

Mesa's exact `bin/git_sha1_gen.py` passes an explicit
`--git-dir=<Mesa source>/.git`, preventing discovery of an enclosing MHAC Git
repository. An independent execution from the active MHAC Git working directory
produced `#define MESA_GIT_SHA1 ""`, with no parent SHA leakage. The provider now
also forces an empty override and checks that generated macro. The official
release archive digest remains the source authority.

## Concrete findings corrected before capture

- Virtual-environment creation originally called ensurepip outside the bounded
  command path. It now runs through the provider's timed subprocess handling.
- Inherited compiler flags and unspecified compiler selection could weaken the
  build receipt. The provider clears those flags, binds exact hashed MSVC tools
  in the Meson native file, and checks the selected compiler/linker identities.
- Mesa's default Windows 8 minimum requires the SDK import library
  `synchronization`. Its exact name is now allowed separately from runtime DLL
  names; arbitrary external libraries remain refused.
- An `exists()` check missed dangling DLL symlinks before copying. The corrected
  installer checks `lexists` and regular/reparse status, leaves matching regular
  files untouched, and creates new files exclusively. Independent execution
  refused a dangling target without creating its outside destination; normal
  copy and identical regular-file reuse succeeded.

## Runtime and licensing boundaries

The intended runtime contains exactly app-local `opengl32.dll` and
`libgallium_wgl.dll`. The helper checks AMD64 DLL headers and import inventories.
The common gates bind names, adjacent paths, exact file hashes, locked source
identity and observed native module-handle paths, and recheck files after
execution. Actual context strings must identify the pinned Mesa version and
softpipe renderer. GL/GLSL version overrides remain excluded. These checks
preserve the genuine application graphics and audio path; they do not fabricate
a supported context or a successful plugin case.

Pinned wheel and generator bytes, Meson options, source/tool manifests,
compiler/SDK identities and license inventories are retained in the provider
receipt. This review does not authorize redistribution. The provider's binary
cache publication remains disabled, and Bespoke's separate bundled-font
redistribution question remains open.

No remaining concrete blocker was found for this controlled experiment. Its
actual Windows configure/build, dependency imports, graphics initialization,
native project state, audio and deliberate refusals must still be judged from
the next campaign. A successful source review does not supply those results.
