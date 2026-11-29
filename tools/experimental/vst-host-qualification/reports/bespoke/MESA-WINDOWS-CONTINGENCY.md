# Windows software OpenGL contingency — source review only

**Disposition: Windows source build/runtime NOT EXECUTED locally.** This is a dependency investigation for the
observed Windows graphics blocker. It does not diagnose the campaign 5 access
violation, establish a Mesa build, or qualify a Bespoke plugin instance. No Mesa
runtime binaries were provisioned during this review. Campaign 6 subsequently
observed `1.1.0 / GDI Generic / Microsoft Corporation` and exited 2 with a
structured graphics BLOCKED report. The source-build experiment is now
implemented in `adapters/bespoke/provision_windows_opengl.py` and its immutable
dependency lock; only an actual successor Windows campaign can establish its
build, loaded-library and graphics results.

## Exact source examined

The official [Mesa 26.2.8 release notes](https://docs.mesa3d.org/relnotes/26.2.8.html)
publish SHA-256
`58878dbad3a4bf7ec29639f5db8e2905631a52169729282a2f2614adf3cecbcf`
for [mesa-26.2.8.tar.xz](https://archive.mesa3d.org/mesa-26.2.8.tar.xz).
The downloaded archive was 68,811,796 bytes and matched that digest. Regular
source files were read from that archive, without running its build scripts.

The decisive sources are `meson.build`, `meson.options`,
`src/gallium/meson.build`, `src/gallium/targets/wgl/meson.build`,
`src/gallium/targets/libgl-gdi/meson.build`,
`src/mesa/glapi/shared-glapi/meson.build`,
`src/gallium/drivers/softpipe/sp_screen.c`,
`src/gallium/targets/wgl/wgl.c`, and the pinned archive's Windows CI scripts.

## Narrow source-build candidate

The source supports a Windows WGL software driver built with `softpipe`, without
LLVM. The actual WGL driver-selection code accepts `GALLIUM_DRIVER=softpipe` and
calls `softpipe_create_screen`. This retains the application's real OpenGL,
NanoVG, native resources, windows and audio pipeline.

This **unexecuted candidate** uses Meson's supported options from the exact source:

```text
meson setup <build> <source>
  --backend=ninja --buildtype=release --wrap-mode=nodownload
  -Db_vscrt=mt -Dauto_features=disabled
  -Dplatforms=windows -Dgallium-drivers=softpipe -Dvulkan-drivers=[]
  -Dllvm=disabled -Ddraw-use-llvm=false
  -Dopengl=true -Dgles2=enabled -Dgles1=disabled
  -Degl=disabled -Dglx=disabled -Dgbm=disabled -Dglvnd=disabled
  -Dzlib=disabled -Dzstd=disabled -Dexpat=disabled -Dxmlconfig=disabled
  -Dshader-cache=disabled -Dspirv-tools=disabled
  -Dmicrosoft-clc=disabled -Dgallium-rusticl=false
  -Dgallium-d3d10umd=false -Dgallium-mediafoundation=disabled
  -Dgallium-va=disabled -Dvideo-codecs=[] -Dtools=[] -Dbuild-tests=false
```

The lines represent one argument-vector invocation, not a ready-to-paste shell
script. A future implementation must inspect the actual Meson configuration,
dependency graph and resulting DLL imports, refuse unexpected dependencies and
retain configuration/build logs. `--wrap-mode=nodownload` prevents unrecorded
subproject acquisition.

`gles2` stays enabled because the pinned Bespoke NanoVG implementation emits
GLSL `#version 100`. With both EGL and GLX disabled, the source does not enter the
ES API wrapper library targets. The deprecated `shared-glapi` option is a no-op
in this Mesa version and is deliberately absent.

This selection avoids the source build of LLVM, Rust, Vulkan drivers,
DirectX-Headers, SPIRV-Tools, libclc, zlib and expat. Shader cache is disabled;
the source already excludes that facility on Windows. Unconditional optional
system-library probes still require an actual configured-dependency receipt.

## Build tools and expected runtime files

The exact source requires Meson **at least 1.4.0**, Python **at least 3.10**, Mako
**at least 0.8.0**, Python `packaging` (or a supported older `distutils`) and
`PyYAML`. Windows OpenGL builds require Flex and Bison. Ninja, an initialized
MSVC x64 compiler environment and the Windows SDK complete the main toolchain.
The [official Meson instructions](https://docs.mesa3d.org/meson.html) support
MSVC with Ninja and recommend the Windows Flex/Bison port and pkg-config.
Actual versions and package/archive hashes are pinned in
`adapters/bespoke/windows-opengl-lock.json` before CI execution.

The archive's `.gitlab-ci/windows/mesa_deps_packages.ps1` uses
WinFlexBison **2.5.24**. The corresponding
[Microsoft winget manifest](https://github.com/microsoft/winget-pkgs/blob/master/manifests/w/WinFlexBison/win_flex_bison/2.5.24/WinFlexBison.win_flex_bison.installer.yaml)
names the upstream asset
`https://github.com/lexxmark/winflexbison/releases/download/v2.5.24/win_flex_bison-2.5.24.zip`
and SHA-256
`39c6086ce211d5415500acc5ed2d8939861ca1696aee48909c7f6daf5122b505`.
The downloaded 1,042,625-byte generator archive matched that hash; local safe
extraction observed 56 regular files, and no generator executable was run on
Linux. The [upstream tagged README](https://github.com/lexxmark/winflexbison/blob/v2.5.24/README.md)
also describes source builds with Visual Studio 2017 or newer.

The WGL targets explicitly produce **`opengl32.dll` and
`libgallium_wgl.dll`**. The GL dispatch libraries are static. The source's
`gallium-wgl-dll-name` default is `libgallium_wgl`. The
[official Windows deployment instructions](https://docs.mesa3d.org/drivers/llvmpipe.html)
describe placing both WGL DLLs beside the application executable. This permits
a confined per-job runtime without replacing system DLLs or changing registry
entries. Actual imports and loaded paths must still be checked after a build.

## Required evidence and limits

Softpipe's source advertises GLSL feature level 400, but that fact is not proof
that a particular WGL context or NanoVG initialization will succeed. Mesa's own
release notes warn that the reported OpenGL version depends on the driver and
context. A future experiment must observe `glGetString` and the existing native
startup checkpoints, without setting a GL version override. It must then run
the same exact-distribution qualification cases and preserve any remaining
startup or processing failure.

Any use must bind the archive digest, effective source tree, compiler/SDK and
generator identities, Meson options, all produced runtime DLL hashes and the
actual loaded GL implementation into host provenance. The existing Bespoke
`resource/` receipt alone would not cover added adjacent graphics DLLs.

This appears practical for a bounded Windows CI experiment: it omits the large
LLVM build and uses the already available MSVC environment. Build duration,
software-rendering performance and startup success are **unmeasured**. A
minutes-to-tens-of-minutes planning allowance is an engineering estimate, not
an observed result. Softpipe is an interpreter and performance must be measured
under the existing external process bounds.

Local validation extracted all 12,812 regular Mesa source files and independently
rehashed that tree. The ten exact archive symlinks concern CI, Android, a README
and nonselected-driver formatting files; the builder accounts for those exact
names/targets and never creates or follows them. Seven adversarial tests exercise
traversal, Windows ADS/device names, case collisions, link/hardlink refusal,
expansion bounds, incompatible PE headers and dangling runtime destination links. These validate the acquisition
boundary; they do not stand in for a Mesa compile or application startup.

The [Mesa license documentation](https://docs.mesa3d.org/license.html) describes
the core as MIT and identifies other component licenses. Preserve the exact
archive's notices, applicable per-file notices and `licenses/` inventory.
Generator licensing and generated-code notices also need a receipt. This
review does not authorize redistributing either Mesa binaries or modified
Bespoke binaries, and does not close Bespoke's separate font redistribution
question.
